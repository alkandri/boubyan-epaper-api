/*
 * Boubyan Bank — AI & DATA GROUP Executive E-Paper Firmware
 * Hardware: Seeed Studio XIAO ePaper Display Board EE02 (XIAO ESP32-S3 Plus) + 13.3" Spectra 6 (1600x1200)
 *
 * Capabilities:
 *   1. Real Hardware Battery Sensing: Enables TPS22916 load switch (GPIO 6), reads 2:1 divider on GPIO 1,
 *      latches GPIO 6 LOW before sleep for ~14 uA ultra-low deep-sleep drain, and computes 0-100% LiPo SoC.
 *   2. USB-C Web Serial Wi-Fi Configurator: Plug USB-C cable into PC and open usb_wifi_configurator.html
 *      in Chrome/Edge to scan networks, update Primary/Backup Wi-Fi, or inspect live battery voltage anytime
 *      without opening the 3D-printed enclosure!
 *   3. Dynamic Deep-Sleep Sync (1..1440 min, default 60 min): Connects via WiFiMulti (Office 2.4GHz -> Backup Hotspot),
 *      fetches docs/config/screens/<screenId>.json to sync the manager's chosen refreshMinutes (persisting changes to NVS),
 *      fetches api/v1/dashboard.json, and optionally draws directly via Seeed_GFX when USE_SEEED_GFX_DISPLAY is enabled.
 *
 * Arduino IDE Board Settings:
 *   - Board: "XIAO_ESP32S3" (or XIAO_ESP32S3_Plus)
 *   - Flash Size: "8MB (64Mb)"
 *   - PSRAM: "OPI PSRAM"
 *   - USB CDC On Boot: "Enabled"
 */

#include <Arduino.h>
#include <Preferences.h>
#include <WiFi.h>
#include <WiFiMulti.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include "driver/gpio.h"

// Uncomment the next line after installing Seeed_GFX library in Arduino IDE to render directly without SenseCraft:
// #define USE_SEEED_GFX_DISPLAY

#ifdef USE_SEEED_GFX_DISPLAY
#include "driver.h"
#include <TFT_eSPI.h>
EPaper epaper;
#endif

Preferences prefs;
WiFiMulti wifiMulti;

#define BAT_ADC_PIN 1   // GPIO 1 (A0): 2:1 LiPo voltage divider on XIAO EE02
#define BAT_EN_PIN  6   // GPIO 6 (A5): TPS22916 load switch gate

String ssid1, pass1, ssid2, pass2, apiUrl;
String screenId = "101";
String screenConfigUrl = "https://alkandri.github.io/boubyan-epaper-api/config/screens/101.json";
int refreshMinutes = 60;

float readBatteryVoltage() {
  gpio_hold_dis((gpio_num_t)BAT_EN_PIN);
  pinMode(BAT_EN_PIN, OUTPUT);
  digitalWrite(BAT_EN_PIN, HIGH);
  delay(12);
  uint32_t mv = analogReadMilliVolts(BAT_ADC_PIN);
  digitalWrite(BAT_EN_PIN, LOW);
  gpio_hold_en((gpio_num_t)BAT_EN_PIN); // Prevent parasitic drain during deep sleep
  return (mv * 2.0f) / 1000.0f;
}

int voltageToPercent(float v) {
  if (v >= 4.18f) return 100;
  if (v <= 3.30f) return 0;
  // Piecewise LiPo discharge curve approximation (3.30V .. 4.18V)
  float norm = (v - 3.30f) / (4.18f - 3.30f);
  int pct = (int)(norm * 100.0f + 0.5f);
  return constrain(pct, 0, 100);
}

String sanitizeScreenId(const String& raw) {
  String out = "";
  for (size_t i = 0; i < raw.length(); i++) {
    char c = raw[i];
    if ((c >= '0' && c <= '9') || (c >= 'a' && c <= 'z') ||
        (c >= 'A' && c <= 'Z') || c == '_' || c == '-') {
      out += c;
    }
  }
  return out.length() > 0 ? out : String("101");
}

String buildDefaultScreenConfigUrl(const String& sid) {
  return String("https://alkandri.github.io/boubyan-epaper-api/config/screens/") + sanitizeScreenId(sid) + ".json";
}

bool parseJsonInt(const String& raw, long& outVal) {
  String s = raw;
  s.trim();
  if (s.length() == 0) return false;
  size_t i = 0;
  if (s[0] == '+' || s[0] == '-') {
    if (s.length() == 1) return false;
    i = 1;
  }
  for (; i < s.length(); i++) {
    if (s[i] < '0' || s[i] > '9') return false;
  }
  outVal = s.toInt();
  return true;
}

int clampRefreshMinutes(long val) {
  if (val < 1L) return 1;
  if (val > 1440L) return 1440;
  return (int)val;
}

void loadSettings() {
  prefs.begin("boubyan", true);
  ssid1 = prefs.getString("ssid1", "");
  pass1 = prefs.getString("pass1", "");
  ssid2 = prefs.getString("ssid2", "");
  pass2 = prefs.getString("pass2", "");
  apiUrl = prefs.getString("url", "https://raw.githubusercontent.com/alkandri/boubyan-epaper-api/main/api/v1/dashboard.json");
  screenId = sanitizeScreenId(prefs.getString("sid", "101"));
  String savedCfgUrl = prefs.getString("cfg_url", "");
  screenConfigUrl = (savedCfgUrl.length() > 5) ? savedCfgUrl : buildDefaultScreenConfigUrl(screenId);
  int savedRef = prefs.getInt("ref", 60);
  refreshMinutes = (savedRef >= 1 && savedRef <= 1440) ? savedRef : 60;
  prefs.end();
}

String extractJsonField(const String& json, const String& key) {
  String pat = "\"" + key + "\"";
  int pos = 0;
  int n = (int)json.length();
  while (pos < n) {
    int idx = json.indexOf(pat, pos);
    if (idx < 0) return "";
    int colon = idx + pat.length();
    while (colon < n && (json[colon] == ' ' || json[colon] == '\t' || json[colon] == '\r' || json[colon] == '\n')) {
      colon++;
    }
    if (colon < n && json[colon] == ':') {
      int v = colon + 1;
      while (v < n && (json[v] == ' ' || json[v] == '\t' || json[v] == '\r' || json[v] == '\n')) {
        v++;
      }
      if (v >= n) return "";
      if (json[v] == '"') {
        v++;
        String out = "";
        while (v < n) {
          char c = json[v];
          if (c == '\\' && v + 1 < n) {
            out += json[v + 1];
            v += 2;
            continue;
          }
          if (c == '"') break;
          out += c;
          v++;
        }
        return out;
      } else {
        int end = v;
        while (end < n && json[end] != ',' && json[end] != '}' && json[end] != ']' &&
               json[end] != ' ' && json[end] != '\t' && json[end] != '\r' && json[end] != '\n') {
          end++;
        }
        return json.substring(v, end);
      }
    }
    pos = idx + pat.length();
  }
  return "";
}

bool extractRefreshMinutesFromJson(const String& json, int& outMinutes) {
  if (json.length() == 0) return false;
  long parsed = 0;
  String raw = extractJsonField(json, "refreshMinutes");
  if (parseJsonInt(raw, parsed)) {
    outMinutes = clampRefreshMinutes(parsed);
    return true;
  }
  raw = extractJsonField(json, "refresh_minutes");
  if (parseJsonInt(raw, parsed)) {
    outMinutes = clampRefreshMinutes(parsed);
    return true;
  }
  return false;
}

int httpGetUrl(const String& url, String& outBody) {
  outBody = "";
  if (url.length() < 6) return -1;
  HTTPClient http;
  http.setConnectTimeout(8000);
  http.setTimeout(10000);
  http.setFollowRedirects(HTTPC_STRICT_FOLLOW_REDIRECTS);
  int code = -1;
  if (url.startsWith("https://")) {
    WiFiClientSecure secureClient;
    secureClient.setInsecure();
    if (http.begin(secureClient, url)) {
      http.addHeader("Cache-Control", "no-cache");
      code = http.GET();
      if (code == 200) {
        outBody = http.getString();
      }
      http.end();
    }
  } else {
    WiFiClient plainClient;
    if (http.begin(plainClient, url)) {
      http.addHeader("Cache-Control", "no-cache");
      code = http.GET();
      if (code == 200) {
        outBody = http.getString();
      }
      http.end();
    }
  }
  return code;
}

void handleUsbSerialCommands(unsigned long listenWindowMs) {
  unsigned long start = millis();
  while (millis() - start < listenWindowMs) {
    if (Serial.available()) {
      String line = Serial.readStringUntil('\n');
      line.trim();
      start = millis();

      if (line.indexOf("\"scan_wifi\"") >= 0) {
        int n = WiFi.scanNetworks();
        Serial.printf("{\"event\":\"scan_result\",\"count\":%d,\"networks\":[", n);
        for (int i = 0; i < n; i++) {
          Serial.printf("\"%s (%ddBm)\"%s", WiFi.SSID(i).c_str(), WiFi.RSSI(i), (i + 1 < n) ? "," : "");
        }
        Serial.println("]}");
      } else if (line.indexOf("\"set_wifi\"") >= 0) {
        String s1     = extractJsonField(line, "ssid");
        String p1     = extractJsonField(line, "pass");
        String s2     = extractJsonField(line, "backup_ssid");
        String p2     = extractJsonField(line, "backup_pass");
        String u      = extractJsonField(line, "api_url");
        String sidRaw = extractJsonField(line, "screen_id");
        String cfgRaw = extractJsonField(line, "screen_cfg_url");
        String refRaw = extractJsonField(line, "refresh_min");

        String nextSid = sidRaw.length() > 0 ? sanitizeScreenId(sidRaw) : screenId;
        long parsedRef = 0;
        int ref = 60;
        if (parseJsonInt(refRaw, parsedRef)) {
          ref = clampRefreshMinutes(parsedRef);
        } else {
          ref = (refreshMinutes >= 1 && refreshMinutes <= 1440) ? refreshMinutes : 60;
        }

        prefs.begin("boubyan", false);
        prefs.putString("ssid1", s1);
        prefs.putString("pass1", p1);
        prefs.putString("ssid2", s2);
        prefs.putString("pass2", p2);
        if (u.length() > 5) prefs.putString("url", u);
        prefs.putString("sid", nextSid);
        if (cfgRaw.length() > 5) {
          prefs.putString("cfg_url", cfgRaw);
        } else if (sidRaw.length() > 0) {
          prefs.putString("cfg_url", "");
        }
        prefs.putInt("ref", ref);
        prefs.end();

        float bv = readBatteryVoltage();
        Serial.printf("{\"event\":\"saved\",\"ssid\":\"%s\",\"backup\":\"%s\",\"screen_id\":\"%s\",\"refresh_min\":%d,\"bat_v\":%.2f,\"bat_pct\":%d}\n",
                      s1.c_str(), s2.c_str(), nextSid.c_str(), ref, bv, voltageToPercent(bv));
        delay(300);
        ESP.restart();
      } else if (line.indexOf("\"reboot\"") >= 0) {
        Serial.println("{\"event\":\"rebooting\"}");
        delay(200);
        ESP.restart();
      }
    }
    delay(20);
  }
}

#ifdef USE_SEEED_GFX_DISPLAY
void renderExecutiveBoardGfx(const String& json, int batPct) {
  epaper.begin();
  epaper.fillScreen(TFT_WHITE);

  // Header bar + Real Battery Percentage Pill
  epaper.setTextColor(TFT_RED, TFT_WHITE);
  epaper.drawString("BOUBYAN  |  AI & DATA GROUP", 48, 36, 4);
  String dateStr = extractJsonField(json, "updated_at");
  String tempStr = extractJsonField(json, "current_c");
  epaper.setTextColor(TFT_BLACK, TFT_WHITE);
  epaper.drawRightString(dateStr + "  |  Kuwait " + tempStr + "  |  BAT " + String(batPct) + "%", 1552, 36, 4);
  epaper.drawLine(48, 88, 1552, 88, TFT_BLACK);

  // Left Red Petal Card (FRONTIER RADAR)
  epaper.fillRoundRect(48, 120, 600, 940, 36, TFT_RED);
  epaper.setTextColor(TFT_WHITE, TFT_RED);
  epaper.drawString("GLOBAL AI INDEX  -  FRONTIER RADAR", 88, 165, 4);
  epaper.drawString(extractJsonField(json, "arena_leader_display") + "  (#1 Arena)", 88, 280, 6);
  epaper.drawString("Agentic Coding: " + extractJsonField(json, "agentic_coding_display"), 88, 430, 4);
  epaper.drawString(extractJsonField(json, "arabic_voice_label") + ": " + extractJsonField(json, "arabic_voice_value"), 88, 500, 4);
  epaper.drawString("AI & DATA GROUP FOCUS", 88, 760, 4);
  epaper.drawString(extractJsonField(json, "boubyan_focus"), 88, 820, 4);

  // Right Editorial Headlines
  epaper.setTextColor(TFT_RED, TFT_WHITE);
  epaper.drawString("01  AI & DATA BREAKTHROUGH", 690, 150, 4);
  epaper.setTextColor(TFT_BLACK, TFT_WHITE);
  epaper.drawString(extractJsonField(json, "ai_breakthrough"), 690, 210, 4);

  epaper.drawString("02  ISLAMIC FINTECH & BANKING AI", 690, 480, 4);
  epaper.drawString(extractJsonField(json, "fintech_ai"), 690, 540, 4);

  epaper.drawString("03  EXECUTIVE BRIEF", 690, 810, 4);
  epaper.drawString(extractJsonField(json, "executive_brief"), 690, 870, 4);

  epaper.update(); // Full 6-color Spectra 6 refresh (~25s), then 0mW paper hold
}
#endif

void setup() {
  Serial.begin(115200);
  delay(500);
  loadSettings();
  float bv = readBatteryVoltage();
  int bpct = voltageToPercent(bv);
  Serial.printf("{\"event\":\"boot\",\"device\":\"XIAO_EE02\",\"group\":\"AI_AND_DATA_GROUP\",\"screen_id\":\"%s\",\"refresh_min\":%d,\"ssid\":\"%s\",\"bat_v\":%.2f,\"bat_pct\":%d}\n",
                screenId.c_str(), refreshMinutes, ssid1.c_str(), bv, bpct);

  handleUsbSerialCommands(ssid1.length() == 0 ? 120000 : 8000);

  if (ssid1.length() > 0) wifiMulti.addAP(ssid1.c_str(), pass1.c_str());
  if (ssid2.length() > 0) wifiMulti.addAP(ssid2.c_str(), pass2.c_str());

  if (wifiMulti.run(15000) == WL_CONNECTED) {
    String cfgBody = "";
    int cfgCode = (screenConfigUrl.length() > 5) ? httpGetUrl(screenConfigUrl, cfgBody) : -1;

    String body = "";
    int code = httpGetUrl(apiUrl, body);

    int prevRefreshMinutes = refreshMinutes;
    int syncedRef = 60;
    if (extractRefreshMinutesFromJson(cfgBody, syncedRef)) {
      refreshMinutes = syncedRef;
    } else if (extractRefreshMinutesFromJson(body, syncedRef)) {
      refreshMinutes = syncedRef;
    } else if (cfgCode == 200 || code == 200) {
      refreshMinutes = 60;
    } else {
      refreshMinutes = clampRefreshMinutes(refreshMinutes);
    }

    if (refreshMinutes != prevRefreshMinutes) {
      prefs.begin("boubyan", false);
      prefs.putInt("ref", refreshMinutes);
      prefs.end();
    }

    Serial.printf("{\"event\":\"api_sync\",\"screen_id\":\"%s\",\"http_code\":%d,\"cfg_http_code\":%d,\"refresh_min\":%d,\"bat_pct\":%d}\n",
                  screenId.c_str(), code, cfgCode, refreshMinutes, bpct);
#ifdef USE_SEEED_GFX_DISPLAY
    if (code == 200 && body.length() > 20) {
      renderExecutiveBoardGfx(body, bpct);
    }
#endif
  } else {
    Serial.println("{\"event\":\"wifi_failed_waiting_usb\"}");
    handleUsbSerialCommands(60000);
  }

  refreshMinutes = clampRefreshMinutes(refreshMinutes);
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
  esp_sleep_enable_timer_wakeup((uint64_t)refreshMinutes * 60ULL * 1000000ULL);
  esp_deep_sleep_start();
}

void loop() {}
