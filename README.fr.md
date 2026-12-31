# SoluVerde – School Calendar

[English](README.md) · Français

> SoluVerde a développé cette intégration avec l’aide de ChatGPT pour la conception, le code, les tests et la documentation.

Cette intégration Home Assistant permettra aux automatisations de savoir
quand chaque élève a cours, y compris les demi-journées et les exceptions.

## Avancement

Version de test **1.0.0-beta.3** pour Home Assistant Core **2026.12.4**
ou ultérieur. Cette bêta couvre les zones A, B et C de métropole. Elle suit les
dates officielles de vacances hors ponts, de minuit à Paris jusqu’à la veille
de la reprise incluse. Les semaines A/B et les exceptions individuelles restent à venir.
Les données proviennent du [ministère de l’Éducation nationale](https://www.data.gouv.fr/dataservices/api-calendrier-scolaire).

## Emploi du temps et mise à jour

Remplacez le dossier de l’intégration et redémarrez HA sans supprimer les profils.
Chaque profil compte 23 entités. Ouvrez **Settings → Devices & services → SoluVerde – School Calendar → Configure**.
Choisissez les jours qui partagent les mêmes horaires et renseignez une ou deux
paires d’heures d’entrée et de sortie. Laissez le premier écran vide et validez
pour passer directement à la semaine. Seule la validation du second écran
enregistre les changements. Vous pouvez y copier les exemples ou saisir plus
de deux créneaux par jour. Saisissez les horaires de Paris dans l’ordre, par exemple `08:30-11:30, 13:30-16:30`
le lundi et `09:00-12:00` le mercredi. Laissez les jours sans cours vides.
Les créneaux doivent être compris entre 03:00 et 23:59 et ne pas se chevaucher.
Videz tous les jours pour désactiver les neuf capteurs d’emploi du temps.
Les profils existants démarrent sans horaires.

- École aujourd’hui et École demain tiennent compte des horaires, des vacances,
  des jours fériés et des ponts. Testez explicitement l’état `on` dans les automatisations.
- Midi sépare le matin de l’après-midi. En classe actuellement indique une
  présence théorique, du début du cours inclus à la fin exclue.
- Prochain jour d’école exclut aujourd’hui. Les prochaines entrée et sortie
  sont calculées séparément, pause déjeuner comprise. La recherche s’arrête
  en cas de couverture insuffisante ou après 366 jours. Les résultats incertains
  restent indisponibles.
- Le motif indique en priorité un jour sans cours prévu, puis les vacances,
  les jours fériés et les ponts. Il affiche « Jour de classe » les jours de cours.

## Sources du calendrier

Quatre capteurs indiquent les jours fériés et ponts scolaires officiels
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
