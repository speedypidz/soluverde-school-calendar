# French School Calendar

Calendrier scolaire français par SoluVerde

Français · [English](README.en.md)

> SoluVerde a développé cette intégration avec l’aide de ChatGPT pour la conception, le code, les tests et la documentation.

Cette intégration Home Assistant permet aux automatisations de savoir
quand chaque élève a cours, y compris les demi-journées et les exceptions.

<!-- ha-marketplace:exclude-start -->
[![Ouvrir dans le Marketplace de Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=speedypidz&repository=ha-french-school-calendar&category=integration)

Ouvrez ce lien avec un compte administrateur connecté à GitHub. Installez l’intégration, redémarrez Home Assistant et reprenez [la configuration](#configuration) à l’étape 2.
<!-- ha-marketplace:exclude-end -->

## Compatibilité et couverture

Version **1.0.0** pour Home Assistant Core **2026.12.4**
ou ultérieur. Cette version couvre les zones A, B, C, la Corse et onze territoires ultramarins (couverture partielle). Elle suit les
dates officielles de vacances hors ponts, de minuit local jusqu’à la veille
de la reprise incluse.
Les données proviennent du [ministère de l’Éducation nationale](https://www.data.gouv.fr/dataservices/api-calendrier-scolaire).

### Calendriers locaux

Dans **Académie ou territoire**, sélectionnez la collectivité. Les dates scolaires
ci-dessous sont intégrées à cette version. Actualiser le flux national ne les prolonge pas.
Les jours fériés sont synchronisés séparément et complétés par les fêtes locales.
Réglez Home Assistant sur le fuseau de l’école. Hors période, les vacances restent inconnues.

| Territoire | Période vérifiée, bornes incluses | Particularité |
| --- | --- | --- |
| Saint-Pierre-et-Miquelon | 02/09/2026 – 01/09/2027 | Pont le 7 mai 2027 |
| Polynésie française | 11/08/2026 – 23/08/2027 | Grandes vacances dès le 3 juillet pour les écoles et CJA, le 4 pour les collèges et lycées |
| Nouvelle-Calédonie | 19/12/2026 – 13/02/2028 | Rentrée le 15 février 2027 |
| Wallis-et-Futuna | 16/02/2026 – 31/12/2026 | Dates scolaires 2027 en attente. Les jours fériés restent disponibles. |

[Saint-Pierre-et-Miquelon](https://www.ac-spm.fr/spip.php?article54=) ·
[SPM 2027](https://www.ac-spm.fr/spip.php?article61=) ·
[Polynésie](https://eps.education.pf/calendrier-scolaire/cal-scolaire/) ·
[Nouvelle-Calédonie](https://www.ac-noumea.nc/spip.php?id_article=24&page=imprimer) ·
[Wallis-et-Futuna](https://data.ac-wf.wf/Calendrier-scolaire-2025.html) ·
[NC – 24/09](https://leginova.gouv.nc/textes-consolides/arrete-hcr-3893-t-du-02-05-1991) ·
[WF – art. 50](https://www.wallis-et-futuna.gouv.fr/contenu/telechargement/14506/119308/file/AIT%20avec%20signature%20-%20MAJ%20DU%2020%20-03-2025.pdf)

### Outre-mer pour 2026-2027

Dans **Académie ou territoire**, sélectionnez directement Saint-Martin ou Saint-Barthélemy
pour obtenir les jours fériés de l’île. Ces deux territoires partagent la zone scolaire
de Guadeloupe. La mi-carême du 4 mars 2027 concerne la Guadeloupe et Saint-Martin uniquement.
Le capteur de pont scolaire inclut les fermetures locales. Utilisez le fuseau local dans Home Assistant.

L’intégration compare le flux national aux calendriers des académies.
La [Guadeloupe](https://www.ac-guadeloupe.fr/media/21487/download) couvre les deux îles.
La [Martinique](https://www.ac-martinique.fr/le-calendrier-scolaire-121727) distingue
deux périodes en mars et avril. En [Guyane](https://www.ac-guyane.fr/le-calendrier-scolaire-121444),
le pont de l’Ascension commence le 30 avril. À [La Réunion](https://www.ac-reunion.fr/le-calendrier-scolaire)
et à [Mayotte](https://www.education.gouv.fr/calendrier-scolaire-100148), la rentrée a lieu en août.

Sans date de reprise validée, la couverture s’arrête après le 3 juillet 2027.
Mayotte est actuellement couverte jusqu’au 22 août 2027 inclus. Les années suivantes
nécessitent une nouvelle vérification. Hors couverture, l’état des vacances reste inconnu.

### Corse

Choisissez **Corse** dans la liste des académies. Les jours fériés nationaux s’appliquent.
Le [calendrier académique](https://www.ac-corse.fr/calendrier-scolaire-122048)
confirme quatre périodes de vacances et le début des vacances d’été le 3 juillet 2027.
Tant que le ministère ne publie pas la période estivale complète, la couverture
s’arrête après cette date. Ajoutez en exception les fermetures locales absentes du flux.

## Mise à jour et emploi du temps

**Si vous utilisez la bêta, réinstallez l'intégration.** Sauvegardez Home Assistant et notez
vos horaires, alternances et exceptions avant de supprimer les entrées et les fichiers
de l'ancienne intégration. Installez French School Calendar, redémarrez Home Assistant
et recréez les profils. Aucune migration automatique n'est prévue. Utilisez le domaine
`french_school_calendar` pour les actions et vérifiez les identifiants des entités
dans les automatisations et les tableaux de bord.

Le fuseau de **Settings → System → General** détermine les horaires, les dates locales et midi.
Les exceptions conservent leurs heures locales. Après un changement de fuseau, redémarrez
Home Assistant. Les vacances métropolitaines conservent les dates officielles françaises.

Utilisez l’heure locale entre 03:00 et 23:59, sans chevauchement, par exemple
`08:25-11:35, 13:25-16:35`. Laissez les jours sans cours vides.
Sans horaires ni événement en cours ou à venir, les neuf capteurs horaires sont indisponibles.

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

## Semaines A et B

La semaine fixe reste le réglage par défaut. Dans **Configure**, activez **Alternate weeks A and B**.
Les horaires affichés deviennent la semaine A. Choisissez une date de semaine A, puis ajustez la semaine B.
La première fois, la semaine B reprend les horaires de A. Effacez les jours sans cours.
Désactiver l’alternance conserve A et supprime B lors de la validation.

L’alternance change le lundi, même au changement d’année. Si la pause est activée,
une semaine de vacances scolaires du lundi au vendredi ne fait pas avancer le cycle.
Choisissez une date de référence proche de la rentrée. Si les données manquent pour compter
les semaines, le cycle peut être indisponible. Les capteurs de semaine indiquent la semaine
civile actuelle et la suivante.

## Calendrier scolaire individuel

Dans **Calendar**, sélectionnez le calendrier scolaire de l’enfant. Les API fournissent
les vacances, les ponts et les jours fériés. Le calendrier applique ensuite les horaires
valides et les exceptions. Les capteurs de présence, les prochains cours et les motifs
lisent les mêmes événements. Les diagnostics de synchronisation suivent chaque API.
L’état du calendrier tient compte de tous les événements visibles, y compris les vacances.
Pour savoir si l’enfant est en cours, utilisez **En classe actuellement**.

### Matin et après-midi

Saisissez les horaires comme avant. Une journée continue `08:25-16:35` crée deux événements
indépendants, de 08:25 à 12:00 et de 12:00 à 16:35, heure locale. À midi, le capteur
reste actif et la fin prévue reste 16:35. Une pause réelle entre deux cours est conservée.
Un remplacement de 09:00 à 11:00 ne touche que le matin. Un ajout ou remplacement
traversant midi crée deux exceptions distinctes. Supprimez les deux pour tout rétablir.

### Préparer une rentrée sans modifier les années précédentes

1. Ouvrez **Configure** et renseignez l’académie et les nouveaux horaires.
2. Choisissez **Valid from**. Par exemple, le 1er septembre 2027 conserve l’ancienne
   semaine jusqu’au 31 août au plus tard. Une date de fin antérieure reste respectée.
3. Renseignez **Valid through** pour définir le dernier jour inclus, ou laissez ce champ vide.
4. Validez puis vérifiez une semaine avant et après le changement.

Une date de début plus tardive archive la version précédente, y compris les semaines A/B
et l’académie. Garder la même date ou laisser les deux débuts vides modifie la dernière
version sur toute sa période. Les périodes archivées ne sont pas modifiables depuis le
formulaire. Hors période, seuls les cours ajoutés manuellement peuvent avoir lieu.
L’historique est recalculé avec les données officielles disponibles. Il ne reconstitue pas
les horaires écrasés avant cette mise à jour.

### Affichage et modifications

Dans **Configure**, affichez ou masquez les cours, les vacances, les jours fériés, les ponts
et les exceptions. Les pauses encadrant midi et les repères A/B du lundi sont facultatifs.
Ces options ne changent pas le calcul des capteurs de cours.
Les légendes, les pauses et les fermetures officielles sont en lecture seule.

- Modifiez l’heure d’un cours dans **Calendar** pour changer ce seul créneau ce jour-là.
- Supprimez un cours pour créer une exception « Cours annulé ». Le reste de la journée est conservé.
- Supprimez l’exception pour retrouver le créneau habituel. Pour déplacer un cours vers une
  autre date, annulez-le puis ajoutez un événement dont le titre commence par `+`.
- Les exceptions restent prioritaires sur l’emploi du temps. Masquer les exceptions ne rétablit pas les cours annulés.

### Créer une exception

Dans **Calendar**, créez un événement dans le calendrier **School calendar** de l’enfant.
Utilisez l’heure locale. Les événements récurrents ne sont pas pris en charge.

| Exemple de titre | Période | Effet |
| --- | --- | --- |
| Grève | Journée entière, un ou plusieurs jours | Annule tous les cours |
| Sortie | 09:00–15:00 | Remplace les horaires du jour |
| + Rattrapage | 10:00–11:00 le samedi | Ajoute un créneau |

Une annulation est prioritaire. Les remplacements d’une même demi-journée se cumulent.
Les ajouts se cumulent avec ces horaires. Les créneaux qui se chevauchent fusionnent.
Chaque créneau doit rester dans une même journée à partir de 03:00. Un cours exceptionnel
peut avoir lieu pendant une fermeture officielle, sans modifier les capteurs de vacances ou de jours fériés.
Supprimez l’événement pour rétablir les horaires habituels.

Les indicateurs signalent les exceptions du jour et du lendemain, ainsi que le motif du jour.
**Prochaine exception** et **Motif de la prochaine exception** indiquent la date et le motif
du premier événement qui commence après aujourd’hui. Pour une même date, une journée entière
est prioritaire, puis le premier créneau horaire. Sans événement futur, les deux capteurs sont indisponibles.

Les titres sont visibles dans Home Assistant et
peuvent figurer dans l’historique. Préférez un motif générique. Les événements restent stockés
localement jusqu’à suppression de l’événement ou du profil.

### Actions

Dans **Developer tools → Actions**, passez en mode YAML. Copiez un seul bloc à la fois et remplacez `calendar.alex_school_calendar` par l’identifiant du calendrier de l’enfant. Adaptez les dates avant d’exécuter l’action.

**Pour une absence le matin**, choisissez **Absence ou annulation de cours** (`cancel`) puis **Matin** (`part: morning`). Laissez les heures vides. Le mode **Cours supplémentaire** (`add`) ajoute du temps de classe et nécessite les deux heures, comme **Modification des horaires** (`replace`).

**Pour une journée sans cours, aucune heure n’est nécessaire.** Seuls `day` et `reason` sont obligatoires dans `data`. Choisissez un motif court, visible dans le calendrier et l’historique.

| Objectif | Mode | Champs à ajouter à `day` et `reason` |
| --- | --- | --- |
| Annuler la journée | `cancel` par défaut | Aucun |
| Annuler plusieurs jours | `cancel` | `last_day` inclus |
| Annuler une demi-journée | `cancel` | `part: morning` ou `part: afternoon` |
| Remplacer les demi-journées concernées | `replace` | `start` et `end` |
| Ajouter un créneau | `add` | `start` et `end` |

Les créneaux commencent au plus tôt à 03:00 et se terminent le même jour, en heure locale. Une annulation sur la journée entière reste prioritaire sur les créneaux.

#### Annuler une journée sans horaires

Le lundi 11 janvier, tous les cours sont annulés. Le planning habituel reprend le lendemain.

```yaml
action: french_school_calendar.add_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  day: "2027-01-11"
  reason: "Grève"
```

#### Annuler les cours d’aujourd’hui

Home Assistant calcule la date à l’exécution.

```yaml
action: french_school_calendar.add_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  day: "{{ now().date().isoformat() }}"
  reason: "Absence"
```

#### Annuler plusieurs jours consécutifs

L’annulation couvre les 18, 19 et 20 janvier. Ne renseignez ni `start` ni `end`.

```yaml
action: french_school_calendar.add_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  mode: "cancel"
  day: "2027-01-18"
  last_day: "2027-01-20"
  reason: "Fermeture de l’établissement"
```

#### Annuler uniquement l’après-midi

Utilisez `morning` pour le matin ou `afternoon` pour l’après-midi. Laissez les heures et
`last_day` vides. Les cours de l’autre demi-journée restent inchangés.

```yaml
action: french_school_calendar.add_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  mode: cancel
  part: afternoon
  day: "2027-01-21"
  reason: "Absence"
```

#### Remplacer uniquement le matin

```yaml
action: french_school_calendar.add_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  mode: replace
  day: "2027-01-21"
  reason: "Atelier"
  start: "09:00:00"
  end: "11:00:00"
```

#### Ajouter un cours le samedi

Le samedi 9 janvier, l’atelier s’ajoute aux cours éventuels. L’action ajoute elle-même le signe `+` au titre.

```yaml
action: french_school_calendar.add_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  mode: "add"
  day: "2027-01-09"
  reason: "Atelier"
  start: "09:00:00"
  end: "11:00:00"
```

#### Supprimer sans identifiant

Pour rétablir le matin du 8 janvier tout en conservant une éventuelle absence l’après-midi,
utilisez le bloc suivant. Omettez `part` pour la journée, ou utilisez `afternoon` pour l’après-midi.
Si plusieurs exceptions correspondent, aucune n’est supprimée. Choisissez alors l’événement
dans **Calendar** ou précisez sa demi-journée. Les filtres d’affichage ne limitent pas la recherche.

```yaml
action: french_school_calendar.remove_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  day: "2027-01-08"
  part: morning
```

Pour rétablir jeudi et vendredi au sein d’une même absence, sans toucher aux jours précédents, utilisez une plage inclusive.

```yaml
action: french_school_calendar.remove_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  day: "2027-01-07"
  last_day: "2027-01-08"
```

Pour supprimer la prochaine exception commençant après aujourd’hui, vérifiez son motif puis exécutez ce bloc. Une absence de plusieurs jours sera supprimée en entier.

```yaml
action: french_school_calendar.remove_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  mode: next
```

#### Supprimer une seule exception

Dans **Developer tools → States**, recherchez le calendrier. L’attribut `uid` désigne la première exception en cours ou à venir. Vérifiez `exception_summary` et `exception_start` avant de recopier cet identifiant. Le titre principal peut désigner un cours. Pour un autre événement, ouvrez-le directement dans **Calendar**.

```yaml
action: french_school_calendar.remove_exception
target:
  entity_id: calendar.alex_school_calendar
data:
  uid: "REMPLACER_PAR_UID"
```

#### Effacer toutes les exceptions d’un enfant

**Attention, cette action supprime toutes les exceptions passées et futures du calendrier ciblé.** Vérifiez l’identifiant avant de confirmer. Les horaires hebdomadaires et l’alternance A/B sont conservés.

```yaml
action: french_school_calendar.clear_exceptions
target:
  entity_id: calendar.alex_school_calendar
data:
  confirm: true
```

## Sources du calendrier

Quatre capteurs indiquent les jours fériés et ponts scolaires officiels
pour aujourd’hui et demain. Un pont dont les deux dates sont identiques dure
un jour. Les intervalles plus longs excluent la date de fin et peuvent
coïncider avec un jour férié. Le capteur de vacances utilisé par Heating
Manager reste indépendant.

Dans **Settings → Devices & services → French School Calendar → Configure**,
choisissez l’académie de chaque enfant. Le régime est automatique. Pour Nancy-Metz,
validez puis choisissez le département de l’école. En Moselle et à Strasbourg,
un écran dédié demande si l’école ferme le Vendredi saint. Choisissez Oui ou Non pour enregistrer le profil.

L’[API gouvernementale](https://calendrier.api.gouv.fr/jours-feries/) dispose
d’un cache quotidien par territoire. En cas de panne sans cache, les valeurs
des jours fériés et leur date de synchronisation sont indisponibles.

## Diagnostic

Chaque source possède une date de dernière synchronisation réussie, une alerte
après 72 heures sans succès (immédiate si la source ne s’est jamais synchronisée)
et un bouton d’actualisation. Le bouton interroge uniquement la source choisie
sans attendre les 24 heures. Tous les profils qui la partagent sont mis à jour.
En cas d’échec, la date et les données précédentes sont conservées.

## Configuration

1. Pour une installation manuelle, copiez le dossier `custom_components/french_school_calendar` au même
   emplacement sous le répertoire de configuration de HA. Redémarrez Home Assistant.
2. Ouvrez **Settings → Devices & services → Add integration → French School Calendar**.
3. Saisissez un nom unique puis cliquez sur **Submit**. Sur l’écran suivant, sélectionnez une académie et choisissez un horaire proposé pour chaque jour ou saisissez le vôtre. Laissez les jours sans cours vides. Utilisez **Add service** pour un autre enfant et **Configure** pour modifier un profil.
4. Vérifiez l’académie, la zone, les six indicateurs du calendrier, les quatre
   indicateurs de diagnostic et les deux boutons. Vérifiez un jour de classe et un jour de vacances avant d’activer les automatisations.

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

## Licence

Copyright © 2026–2027 Nicolas Davesne (SoluVerde).

French School Calendar est distribué sous la [licence publique générale GNU, version 3 uniquement](LICENSE)
(`GPL-3.0-only`). Le logiciel est fourni sans garantie dans les limites permises par la loi.
