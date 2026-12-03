'use strict';
/* Français / arabe (RTL). Traduction par dictionnaire appliquée au DOM ; les noms saisis par
   l'utilisateur sont protégés avec l'attribut data-nt. */
(function () {
  const AR = {
    'Gestion intelligente de restaurant': 'إدارة ذكية للمطاعم', 'Se déconnecter': 'تسجيل الخروج',
    'Créer votre restaurant': 'أنشئ مطعمك', 'Connexion': 'تسجيل الدخول', 'Nom du restaurant': 'اسم المطعم',
    'Votre nom': 'اسمك', 'E-mail': 'البريد الإلكتروني', 'Mot de passe (8 caractères min.)': 'كلمة السر (8 أحرف على الأقل)',
    'Mot de passe': 'كلمة السر', 'Créer le compte': 'إنشاء الحساب', 'Se connecter': 'دخول',
    'J’ai déjà un compte': 'لدي حساب', 'Créer un restaurant': 'إنشاء مطعم', 'Démo :': 'تجربة :',
    'Tableau de bord': 'لوحة القيادة', 'Salle': 'القاعة', 'Commandes': 'الطلبات', 'Commande': 'الطلب', 'Cuisine': 'المطبخ',
    'Stock': 'المخزون', 'Plats': 'الأطباق', 'Assistant du gérant': 'مساعد المسيّر', 'Assistant': 'المساعد', 'Équipe': 'الفريق',
    'Réservations': 'الحجوزات', 'Fidélité': 'الولاء', 'Prévisions': 'التوقعات', 'Caméra': 'الكاميرا', 'Sites': 'الفروع',
    'Chiffre d’affaires du jour': 'إيرادات اليوم', 'Marge brute': 'الهامش الإجمالي', 'Tables occupées': 'طاولات مشغولة',
    'Plats les plus vendus': 'الأطباق الأكثر مبيعًا', 'Aucune vente aujourd’hui.': 'لا مبيعات اليوم.', 'Alertes': 'تنبيهات',
    'Aucune alerte.': 'لا تنبيهات.', 'Le tableau de bord est réservé au gérant et à la caisse.': 'لوحة القيادة مخصصة للمسيّر والصندوق.',
    'Plan de salle': 'مخطط القاعة',
    'Table libre : installer les clients. Occupée : prendre la commande. À nettoyer : libérer.': 'طاولة حرة: أجلس الحرفاء. مشغولة: خذ الطلب. للتنظيف: حرّرها.',
    'Libre': 'حرة', 'Occupée': 'مشغولة', 'À nettoyer': 'للتنظيف', 'Réservée': 'محجوزة', 'pl.': 'مقعد', 'pers.': 'أشخاص',
    'Aucune table.': 'لا طاولات.', 'Ajouter une table': 'إضافة طاولة', 'Numéro': 'الرقم', 'Places': 'المقاعد', 'Ajouter': 'إضافة',
    'QR table': 'QR طاولة', 'Table': 'طاولة', 'table': 'طاولة', 'Menu': 'القائمة', 'Nouvelle commande': 'طلب جديد',
    'Choisir une table': 'اختر طاولة', 'Total :': 'المجموع :', 'Envoyer en cuisine': 'أرسل إلى المطبخ',
    'Aucun plat. Créez-en dans l’onglet Plats.': 'لا أطباق. أنشئ أطباقًا في تبويب الأطباق.',
    'Reçues': 'مستلمة', 'En préparation': 'قيد التحضير', 'Prêtes': 'جاهزة', 'À encaisser': 'للدفع', 'Commencer': 'ابدأ',
    'Prête': 'جاهز', 'Servie': 'قُدّم', 'Espèces': 'نقدًا', 'Carte': 'بطاقة', 'retard': 'تأخر', 'Aucune commande.': 'لا طلبات.',
    'Client fidélité': 'حريف الولاء', 'Sans client': 'بدون حريف', 'Points à utiliser': 'نقاط للاستعمال', 'Annuler': 'إلغاء',
    'Nouvel ingrédient': 'مكوّن جديد', 'Nom': 'الاسم', 'Unité (kg)': 'الوحدة (كغ)', 'Stock initial': 'المخزون الأولي', 'Seuil': 'الحد الأدنى',
    'Coût/unité (DT)': 'التكلفة/وحدة (د.ت)', 'Achat': 'شراء', 'Coût et marge par plat': 'التكلفة والهامش لكل طبق',
    'Plat': 'الطبق', 'Prix (DT)': 'السعر (د.ت)', 'Prix': 'السعر', 'Coût': 'التكلفة', 'Marge': 'الهامش', 'marge': 'هامش',
    'Aucun ingrédient.': 'لا مكونات.', 'Quantité achetée': 'الكمية المشتراة', 'Coût total payé (DT) :': 'التكلفة الإجمالية (د.ت) :',
    'Nom du plat': 'اسم الطبق', 'Recette (quantité par portion)': 'الوصفة (الكمية لكل حصة)',
    'Ajoutez d’abord des ingrédients.': 'أضف المكونات أولًا.', 'Créer le plat': 'إنشاء الطبق', 'Disponible': 'متوفر', 'Masqué': 'مخفي',
    'Posez une question sur les ventes, les marges, le stock, la cuisine ou demain.': 'اطرح سؤالًا عن المبيعات أو الهوامش أو المخزون أو المطبخ أو الغد.',
    'Votre question': 'سؤالك', 'Demander': 'اسأل', 'Ajouter un employé': 'إضافة موظف', 'Serveur': 'نادل', 'Cuisinier': 'طبّاخ', 'Caissier': 'أمين الصندوق',
    'Nouvelle réservation': 'حجز جديد', 'Nom du client': 'اسم الحريف', 'Téléphone': 'الهاتف', 'Personnes': 'عدد الأشخاص', 'Réserver': 'احجز',
    'Arrivé': 'وصل', 'Absent': 'لم يحضر', 'Aucune réservation ce jour.': 'لا حجوزات هذا اليوم.', 'Date': 'التاريخ',
    'Confirmée': 'مؤكد', 'Arrivée': 'وصل', 'Annulée': 'ملغى', 'Absente': 'غياب', 'Terminée': 'منتهي',
    'Programme de fidélité': 'برنامج الولاء', 'Rechercher (nom ou téléphone)': 'بحث (الاسم أو الهاتف)', 'Chercher': 'بحث',
    'Nouveau client': 'حريف جديد', 'Le client accepte l’enregistrement de ses données': 'الحريف يوافق على تسجيل بياناته',
    'points': 'نقطة', 'visites': 'زيارات', 'Effacer': 'حذف', 'Aucun client.': 'لا حرفاء.',
    '1 point par DT dépensé, 100 points = 5 DT de réduction.': 'نقطة لكل دينار منفق، و100 نقطة = خصم 5 دنانير.',
    'Prévisions de demain': 'توقعات الغد', 'Commandes attendues': 'طلبات متوقعة', 'Couverts réservés': 'مقاعد محجوزة',
    'Tendance des ventes (7 j)': 'اتجاه المبيعات (7 أيام)', 'Confiance': 'الثقة', 'faible': 'ضعيفة', 'moyenne': 'متوسطة',
    'Commandes par heure': 'الطلبات حسب الساعة', 'Plats attendus': 'الأطباق المتوقعة',
    'Ingrédients : autonomie et achats conseillés': 'المكونات: الاستقلالية والمشتريات المقترحة', 'Ingrédient': 'المكوّن',
    'Jours restants': 'أيام متبقية', 'À acheter': 'للشراء', 'Estimation simple par moyennes ; elle s’améliore avec l’historique.': 'تقدير بسيط بالمتوسطات ويتحسن مع تراكم السجل.',
    'Pas encore d’historique.': 'لا يوجد سجل بعد.', 'Occupation par caméra': 'الإشغال بالكاميرا', 'Personnes détectées': 'أشخاص مرصودون',
    'Caméras en ligne': 'كاميرات متصلة', 'Affluence moyenne par heure (7 j)': 'متوسط الازدحام حسب الساعة (7 أيام)',
    'Tables les plus fréquentées': 'الطاولات الأكثر ارتيادًا', 'Appareils caméra': 'أجهزة الكاميرا', 'Nom de la caméra': 'اسم الكاميرا',
    'Créer une clé': 'إنشاء مفتاح', 'Clé affichée une seule fois :': 'المفتاح يظهر مرة واحدة :', 'hors ligne': 'غير متصل', 'en ligne': 'متصل',
    'Aucune caméra enregistrée.': 'لا كاميرا مسجلة.', 'Seuls des comptages sont envoyés, jamais d’images.': 'تُرسل الأعداد فقط وليس الصور أبدًا.',
    'Enseigne': 'العلامة', 'Créer une enseigne': 'إنشاء علامة تجارية', 'Nom de l’enseigne': 'اسم العلامة', 'Mes sites': 'فروعي', 'Aller': 'ذهاب',
    'Site actuel': 'الفرع الحالي', 'Ajouter un site': 'إضافة فرع', 'Nom du site': 'اسم الفرع', 'Copier le menu et les recettes': 'نسخ القائمة والوصفات',
    'Vue consolidée (aujourd’hui)': 'نظرة موحدة (اليوم)', 'Total': 'المجموع', 'Site': 'الفرع', 'Ticket moyen': 'متوسط الفاتورة',
    'Regrouper vos restaurants dans une enseigne pour les piloter ensemble.': 'اجمع مطاعمك في علامة واحدة لإدارتها معًا.',
    'Réservé au gérant du restaurant.': 'مخصص لمسيّر المطعم.',
    'Réserver une table': 'احجز طاولة', 'Commander': 'اطلب', 'Commande envoyée': 'تم إرسال الطلب', 'Elle arrive en cuisine.': 'ستصل إلى المطبخ.',
    'Commander autre chose': 'اطلب شيئًا آخر', 'indisponible': 'غير متوفر', 'Entrées': 'المقبلات', 'Autres': 'أخرى', 'Chargement…': 'جاري التحميل…',
    'Lien invalide. Scannez le QR code de votre table.': 'رابط غير صالح. امسح رمز QR الخاص بطاولتك.', 'Menu indisponible.': 'القائمة غير متاحة.',
    'Réservation enregistrée. À bientôt !': 'تم تسجيل الحجز. نراكم قريبًا!',
    'Table ajoutée.': 'تمت إضافة الطاولة.', 'Commande envoyée en cuisine.': 'أُرسل الطلب إلى المطبخ.', 'Commande encaissée.': 'تم دفع الطلب.',
    'Achat enregistré.': 'تم تسجيل الشراء.', 'Ingrédient ajouté.': 'تمت إضافة المكوّن.', 'Plat créé.': 'تم إنشاء الطبق.',
    'Compte créé.': 'تم إنشاء الحساب.', 'Choisissez une table.': 'اختر طاولة.', 'Ajoutez au moins un plat.': 'أضف طبقًا واحدًا على الأقل.',
    'Saisissez une question.': 'اكتب سؤالًا.', 'Session expirée': 'انتهت الجلسة', 'Réservation créée.': 'تم الحجز.', 'Client ajouté.': 'تمت إضافة الحريف.',
    'Clé créée.': 'تم إنشاء المفتاح.', 'Enseigne créée.': 'تم إنشاء العلامة.', 'Site ajouté.': 'تمت إضافة الفرع.',
    'Stock insuffisant :': 'المخزون غير كافٍ :', 'Aucune table disponible sur ce créneau': 'لا توجد طاولة متاحة في هذا الوقت',
    'Table déjà réservée sur ce créneau': 'الطاولة محجوزة في هذا الوقت', 'Table trop petite pour ce groupe': 'الطاولة صغيرة لهذه المجموعة',
    'La date de réservation est passée': 'تاريخ الحجز قد مضى', 'Points insuffisants': 'النقاط غير كافية',
    'Le consentement du client est obligatoire': 'موافقة الحريف إجبارية', 'E-mail ou mot de passe incorrect': 'البريد أو كلمة السر غير صحيحة',
    'Cet e-mail est déjà utilisé': 'هذا البريد مستعمل', 'Droits insuffisants': 'صلاحيات غير كافية',
    'Un client avec ce téléphone existe déjà': 'يوجد حريف بهذا الهاتف', 'DT': 'د.ت', ' min': ' د',
  };
  const keys = Object.keys(AR).sort((a, b) => b.length - a.length);
  let lang = localStorage.getItem('rv_lang') || 'fr';
  const tr = s => {
    if (lang !== 'ar') return s;
    let out = String(s);
    for (const k of keys) if (out.includes(k)) out = out.split(k).join(AR[k]);
    return out;
  };
  function walk(root) {
    if (lang !== 'ar') return;
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), nodes = [];
    let n; while ((n = w.nextNode())) nodes.push(n);
    nodes.forEach(t => {
      if (t.parentElement && t.parentElement.closest('[data-nt],script,style')) return;
      const v = tr(t.nodeValue); if (v !== t.nodeValue) t.nodeValue = v;
    });
    root.querySelectorAll('[placeholder],[aria-label],[title]').forEach(e => {
      if (e.closest('[data-nt]')) return;
      ['placeholder', 'aria-label', 'title'].forEach(a => { if (e.hasAttribute(a)) e.setAttribute(a, tr(e.getAttribute(a))); });
    });
  }
  function apply() {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
  }
  function setLang(l) { lang = l; localStorage.setItem('rv_lang', l); apply(); }
  apply();
  window.I18N = {tr, walk, setLang, apply, get lang() { return lang; }};
})();
