# SoluVerde – School Calendar

[English](README.md) · Français

Cette intégration Home Assistant permettra aux automatisations de savoir
quand chaque élève a cours, y compris les demi-journées et les exceptions.

## Avancement

Première version prévue **1.0.0-beta.1** pour Home Assistant Core **2026.12.4**
ou ultérieur. Cette bêta couvre les zones A, B et C de métropole. Elle suit les
dates officielles de vacances hors ponts, de minuit à Paris jusqu’à la veille
de la reprise incluse. Les horaires et les emplois du temps viendront ensuite.
Les données proviennent du [ministère de l’Éducation nationale](https://www.data.gouv.fr/dataservices/api-calendrier-scolaire).

## Installation manuelle

1. Copiez le dossier `custom_components/soluverde_school_calendar` au même
   emplacement sous le répertoire de configuration de HA. Redémarrez Home Assistant.
2. Ouvrez **Settings → Devices & services → Add integration → SoluVerde – School Calendar**.
3. Saisissez un nom unique et sélectionnez une académie. Répétez pour un autre profil.
4. Vérifiez l’académie, la zone, les vacances aujourd’hui et demain, la dernière
   synchronisation et l’alerte de péremption. Laissez le chauffage déconnecté pendant les tests.

La première installation requiert Internet. Les profils partagent un export
quotidien enregistré localement. Aucun nom de profil n’est envoyé au ministère.
Une alerte apparaît après 72 heures sans synchronisation. Une date sans couverture
donne `unavailable`, y compris en septembre si les vacances d’été précédentes
manquent. Pour retirer un profil, supprimez son entrée et redémarrez.

Lancez `python -m unittest discover -s tests -v` avec Python 3.13+ et les fuseaux
IANA. Le test de démarrage séparé nécessite Home Assistant et Internet.

## Contribuer

Rédiger le code, les commentaires, les commits et les états internes en anglais.
Maintenir les mêmes clés dans les traductions natives de Home Assistant
`translations/en.json` et `translations/fr.json`. Utiliser des profils fictifs dans les tests.
