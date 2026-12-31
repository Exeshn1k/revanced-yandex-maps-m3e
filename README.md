# ReVanced patch: M3 Expressive для Яндекс Карт 31.1.5

ReVanced-патч для `ru.yandex.yandexmaps` **31.1.5 (739740290)** — Material 3 Expressive редизайн с 6 палитрами, экраном «Темы и стиль», новой иконкой и splash, скруглёнными плитками маршрутов, M3-анимациями нажатий, удалением рекламы/трекеров/VPN-блокера/Алисы и исправленным входом в Яндекс-аккаунт.

> Неофициальный патч. Не связан с Яндексом или ReVanced. Только для личного использования и APK, которыми вы владеете. Лицензия GPL-3.0.

## Что делает патч

- **Material 3 Expressive**: 6 палитр (Яндекс, Изумруд, Фиалка, Янтарь, Океан, Графит), светлая/тёмная тема, palette-qualified ресурсы для всех ролей M3 и токенов приложения.
- **Экран «Темы и стиль»** отдельным пунктом основных настроек: выбор палитры (круглые 4-квадрантные свотчи), языка (системный / русский / English), лаборатория; fallback-режим при ошибке; переключение применяется сразу.
- **v1.2.0**: профиль принудительно классический (`qw60.F` → `RootProfileController`) даже при UGC-эксперименте: хедер аккаунта + ровно 6 пунктов (Настройки, Офлайн-карты, История заказов, Поддержка, Парковки, Редактор карт); карточка раскрывается из кружка профиля (circular reveal + пружинный scale 360–430 мс, M3 Expressive). Новый серверный `BottomTabBarView` фильтруется через `M3BottomTabBar`: вкладка «Свои Плюсы» скрыта, иконки вкладок — Material rounded `m3e_ic_tab_*`. Строка быстрых категорий убрана без пустого промежутка под поиском.
- **Material rounded иконки**: 34 векторных 24dp-иконки, извлечённые из встроенного шрифта Material Icons (`*_rounded`): 26 быстрых категорий, 7 нижних вкладок и закладки. `M3Icons.rebrandCategory()` подменяет серверные/локальные иконки `SearchCategory` на palette-tinted Material-иконки, сохраняя id/подпись/поиск/аналитику/клик; фон контейнера — `secondary_container` выбранной палитры.
- **Новая иконка и splash**: цветок с map-pin, 6 adaptive-icon для палитр; launcher-alias меняет иконку под выбранную палитру; splash рисуется в цветах палитры с пружинной анимацией. Смена палитры не закрывает текущую задачу.
- **Маршруты**: активная карусель режимов (`RouteTabsView` / `ka41`) — скруглённые плитки 16dp, контрастный невыбранный контейнер, ripple и пружинное сжатие при нажатии.
- **M3-нажатия** (`M3Motion`): пружинное сжатие/overshoot для кнопок `GeneralButtonView`, плиток маршрутов, свотчей, сегментов, кнопок темы.
- **Без рекламы**: Yandex Mobile Ads, AdMob, AdvertKit, рекламные секции startup-конфига.
- **Без трекеров**: AppMetrica (dataSending/adv/location off), AppsFlyer no-op, Facebook SDK auto-events off; удалены рекламные разрешения и компоненты.
- **Без VPN-блокера** и **без Алисы** в UI (строка настроек, кнопки поиска, иконки).
- **Вход в Яндекс-аккаунт**: Maps использует отдельный тип аккаунта `com.yandex.passport.maps`, не конфликтует с `ru.yandex.music`; отключены проверка подписи и проверка нестандартного типа аккаунта Passport.
- Восстановлены drawable из `split_config.xxhdpi.apk` (иначе поиск/видео падали с `Resources$NotFoundException`).

## Быстрый способ: одним скриптом (APKM → установочный APKS)

Нужны **Python 3.10+** и **Java 17+**. Скрипт сам скачает ReVanced CLI 6.0.0, патч-бандл (если нет локальной сборки) и uber-apk-signer.

```bash
git clone https://github.com/Exeshn1k/revanced-yandex-maps-m3e.git
cd revanced-yandex-maps-m3e

python scripts/patch_apkm.py "C:\path\to\ru.yandex.yandexmaps_31.1.5-739740290_2arch_1dpi_....apkm"
```

Результат:

- `dist/apks/base.apk` — пропатченный base;
- `dist/apks/split_config.*.apk` — оригинальные split-конфиги, переподписанные тем же debug-ключом;
- `dist/YandexMaps-31.1.5-m3e-revanced.apks` — архив для SAI / `adb install-multiple`.

Установка по ADB (удобнее из вывода скрипта):

```powershell
adb install-multiple -r dist\apks\base.apk dist\apks\split_config.arm64_v8a.apk dist\apks\split_config.armeabi_v7a.apk dist\apks\split_config.xxhdpi.apk
```

Или откройте `.apks` в **SAI (Split APKs Installer)**.

> **Важно:** сборка подписана debug-ключом. Официальную версию Яндекс Карт нужно удалить перед установкой (данные/аккаунт придётся войти заново). Не устанавливайте поверх официальной версии. Оставьте установленной `ru.yandex.music` — конфликт типов аккаунта исправлен патчем.

### Почему скрипт подписывает сам

В `revanced-cli-6.0.0-all.jar` на десктопных JVM встроенный BouncyCastle-подписыватель падает с `JCE cannot authenticate the provider BC` уже **после** успешного применения патча (выровненный APK лежит во временной папке). Скрипт забирает этот APK и подписывает base + split-конфиги через `uber-apk-signer`, чтобы патч работал «из коробки». Если в вашей версии CLI подпись работает, скрипт использует готовый вывод CLI.

## ReVanced Manager / Console

- Скачайте `yandex-maps-m3e.rvp` из раздела **Releases** (или соберите сами, см. ниже).
- Патч: **«M3 Expressive: Яндекс Карты»**, совместимость: `ru.yandex.yandexmaps` версии `31.1.5`. Внутренний ресурсный патч включается автоматически как зависимость.
- Для APKM со split-конфигами надёжнее использовать `scripts/patch_apkm.py`: ReVanced Manager/CLI патчат один APK, а приложению всё равно нужны split-библиотеки. Готовый `.apks` из скрипта ставится через SAI.

## Сборка патча из исходников

```bash
./gradlew buildAndroid
# Windows: .\gradlew.bat buildAndroid
```

Готовый файл: `patches/build/libs/yandex-maps-m3e.rvp`.

Что внутри:

- `patches/src/main/kotlin/.../M3ExpressivePatch.kt` — ReVanced `bytecodePatch` + `resourcePatch`;
- `GeneratedPatches.kt` — 41 метод и 2 поля, перенесённые из проверенной M3-сборки;
- `patches/src/main/resources/extensions/yandexmaps-m3e.rve` — DEX с Java-классами `PaletteRuntime`, `M3SettingsActivity`, `M3SplashActivity`, `M3Motion`, `M3Icons`, `PaletteCatalog`;
- `patches/src/main/resources/yandexmaps/m3e_resources.zip` — 682 изменённых/добавленных ресурса (палитры, иконки Material rounded, splash, layout-правки, drawable из split);
- `patches/src/main/resources/yandexmaps/AndroidManifest.xml` — итоговый манифест (алиасы, splash, localeConfig, удалённые компоненты);
- `scripts/patch_apkm.py` — автоматизация APKM → ReVanced CLI → подпись → `.apks`.

## Проверка

- `./gradlew buildAndroid` — успешно; `.rvp` содержит JVM-классы, `classes.dex` (для Manager), `.rve` и ресурсный оверлей.
- ReVanced CLI 6.0.0 применяет патч к стоковому `base.apk` 31.1.5: `"M3 Expressive: Яндекс Карты" succeeded`, 27 dex, ресурсный оверлей и манифест применены.
- Семантическое сравнение результата с проверенной M3-сборкой: все 41 метод совпадают (отличия только в именах меток/регистров и `const-string/jumbo` после round-trip), 2 поля `m3eListener` добавлены, 6 классов расширения присутствуют, ключевые ресурсы и значения цветов совпадают.
- `scripts/patch_apkm.py` прогнан end-to-end на стоковом APKM 31.1.5; подписанный base + split-конфиги установлены на тестовое устройство (M2102K1G, Android 16): приложение запускается, MapActivity открывается, Material rounded иконки категорий и вкладок отображаются, `VerifyError`/`FATAL EXCEPTION` в logcat нет.
- Ограничения: патч совместим только с версией 31.1.5; на других версиях адреса методов/ресурсов отличаются. Иконка лаунчера использует alias-переключение (некоторые лаунчеры могут кэшировать иконку). Краш настроек на «другом устройстве» не воспроизведён; в M3-экране есть fallback.

## Лицензия

GNU General Public License v3.0. Используйте на свой страх и риск; исходный APK Яндекс Карт в репозитории не распространяется.
