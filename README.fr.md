# SoluVerde – School Calendar

[English](README.md) · Français

> SoluVerde a développé cette intégration avec l’aide de ChatGPT pour la conception, le code, les tests et la documentation.

Cette intégration Home Assistant permettra aux automatisations de savoir
quand chaque élève a cours, y compris les demi-journées et les exceptions.

## Avancement

Version de test **1.0.0-beta.2** pour Home Assistant Core **2026.12.4**
ou ultérieur. Cette bêta couvre les zones A, B et C de métropole. Elle suit les
dates officielles de vacances hors ponts, de minuit à Paris jusqu’à la veille
de la reprise incluse. Les horaires et les emplois du temps viendront ensuite.
Les données proviennent du [ministère de l’Éducation nationale](https://www.data.gouv.fr/dataservices/api-calendrier-scolaire).

## Mise à jour depuis la bêta 1

Remplacez uniquement le dossier de l’intégration, puis redémarrez HA sans
supprimer les profils. Chaque profil compte désormais 14 entités. Quatre
nouveaux capteurs indiquent les jours fériés et ponts scolaires officiels
pour aujourd’hui et demain. Un pont dont les deux dates sont identiques dure
un jour. Les intervalles plus longs excluent la date de fin et peuvent
coïncider avec un jour férié. Le capteur de vacances utilisé par Heating
Manager reste indépendant.

Dans **Settings → Devices & services → SoluVerde – School Calendar → Configure**,
sélectionnez le régime applicable. Strasbourg utilise par défaut le régime
Alsace-Moselle avec Vendredi saint. Les autres académies utilisent le régime
général. En Moselle (académie de Nancy-Metz), choisissez manuellement
Alsace-Moselle et vérifiez si le Vendredi saint s’applique à votre commune.

L’[API gouvernementale](https://calendrier.api.gouv.fr/jours-feries/) dispose
d’un cache quotidien par territoire. En cas de panne sans cache, les valeurs
des jours fériés et leur date de synchronisation sont indisponibles.

## Diagnostic

Chaque source possède une date de dernière synchronisation réussie, une alerte
après 72 heures sans succès (immédiate si la source ne s’est jamais synchronisée)
et un bouton d’actualisation. Le bouton interroge uniquement la source choisie
sans attendre les 24 heures. Tous les profils qui la partagent sont mis à jour.
En cas d’échec, la date et les données précédentes sont conservées.

L’ancien capteur « Données périmées » surveille désormais le calendrier scolaire
seul. Si vous utilisiez une version précédente de la bêta 2, combinez les deux
alertes avec **OU** pour continuer à surveiller les deux sources.

## Installation manuelle

1. Copiez le dossier `custom_components/soluverde_school_calendar` au même
   emplacement sous le répertoire de configuration de HA. Redémarrez Home Assistant.
2. Ouvrez **Settings → Devices & services → Add integration → SoluVerde – School Calendar**.
3. Saisissez un nom unique et sélectionnez une académie. Répétez pour un autre profil.
4. Vérifiez l’académie, la zone, les six indicateurs du calendrier, les quatre
   indicateurs de diagnostic et les deux boutons. Laissez le chauffage déconnecté pendant les tests.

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
