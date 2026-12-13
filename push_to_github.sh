#!/usr/bin/env bash
set -e
REPO_NAME="${1:-boubyan-epaper-api}"
GITHUB_USER="${2:-alkandri}"

echo "🚀 رفع منظومة شاشة AI & DATA GROUP إلى https://github.com/${GITHUB_USER}/${REPO_NAME} ..."
git init -b main
git add .
git commit -m "feat: Boubyan AI & DATA GROUP Frontier Radar 1600x1200 Spectra-6 System (XIAO EE02)" || true

if command -v gh >/dev/null 2>&1; then
  gh repo create "${GITHUB_USER}/${REPO_NAME}" --public --source=. --remote=origin --push
  echo "✅ تم إنشاء المستودع وتفعيل التحديث التلقائي كل ساعة بنجاح!"
else
  git remote add origin "https://github.com/${GITHUB_USER}/${REPO_NAME}.git" 2>/dev/null || true
  git push -u origin main
  echo "✅ تم رفع الملفات بنجاح!"
fi

echo ""
echo "📌 الخطوة التالية (مرة واحدة فقط):"
echo "1) افتح Settings -> Pages في مستودع GitHub واختر Branch: main والمجلد: /docs ثم Save."
echo "2) في منصة sensecraft-hmi.seeed.cc ضع رابط الصورة التالي (1600x1200) مع Battery Widget في الزاوية اليمنى:"
echo "   https://${GITHUB_USER}.github.io/${REPO_NAME}/live_screen_sensecraft_1600x1200.png"
