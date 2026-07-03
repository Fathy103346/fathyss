# بوت حماية الجروبات

## الإعداد
1. اعمل بوت من @BotFather وخد التوكن
2. افتح protection_bot.py وحط:
   - BOT_TOKEN = التوكن بتاعك
   - INITIAL_PRIMARY_DEVELOPER = آيدي حسابك (خده من @userinfobot)
3. ثبّت المكتبات: pip install -r requirements.txt
4. شغّل: python protection_bot.py
5. ضيف البوت أدمن في أي جروب، وديله صلاحية "حظر/تقييد الأعضاء"

## الأوامر
راجع التعليقات في أول ملف protection_bot.py لشرح كامل لكل الأوامر.

## النشر على Railway
1. ارفع المجلد ده على GitHub (repo جديد)
2. سجل في railway.app بحساب GitHub
3. New Project → Deploy from GitHub repo → اختار الـ repo
4. من Settings تأكد إن Start Command = python protection_bot.py
5. Deploy وهيشتغل تلقائي
