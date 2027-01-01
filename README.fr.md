# SoluVerde – School Calendar

[English](README.md) · Français

> SoluVerde a développé cette intégration avec l’aide de ChatGPT pour la conception, le code, les tests et la documentation.

Cette intégration Home Assistant permettra aux automatisations de savoir
quand chaque élève a cours, y compris les demi-journées et les exceptions.

## Avancement

Version de test **1.0.0-beta.4** pour Home Assistant Core **2026.12.4**
ou ultérieur. Cette bêta couvre les zones A, B et C de métropole. Elle suit les
dates officielles de vacances hors ponts, de minuit à Paris jusqu’à la veille
de la reprise incluse.
Les données proviennent du [ministère de l’Éducation nationale](https://www.data.gouv.fr/dataservices/api-calendrier-scolaire).

## Emploi du temps et mise à jour

Remplacez le dossier de l’intégration et redémarrez HA sans supprimer les profils.
Chaque profil compte 31 entités. Ouvrez **Settings → Devices & services → SoluVerde – School Calendar → Configure**.
Modifiez l’académie et les sept jours sur le même formulaire. Les horaires existants sont conservés.
Utilisez l’heure de Paris entre 03:00 et 23:59, sans chevauchement, par exemple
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

## Calendrier des exceptions

Dans **Calendar**, créez un événement dans le calendrier **School exceptions** de l’enfant.
Utilisez l’heure de Paris. Les événements récurrents ne sont pas pris en charge.

| Exemple de titre | Période | Effet |
| --- | --- | --- |
| Grève | Journée entière, un ou plusieurs jours | Annule tous les cours |
| Sortie | 09:00–15:00 | Remplace les horaires du jour |
| + Rattrapage | 10:00–11:00 le samedi | Ajoute un créneau |

Une annulation est prioritaire. Plusieurs remplacements le même jour forment ensemble le nouvel emploi du temps.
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

Dans **Developer tools → Actions**, passez en mode YAML. Copiez un seul bloc à la fois et remplacez `calendar.alex_school_exceptions` par l’identifiant du calendrier de l’enfant. Adaptez les dates avant d’exécuter l’action.

**Pour une journée sans cours, aucune heure n’est nécessaire.** Seuls `day` et `reason` sont obligatoires dans `data`. Choisissez un motif court, visible dans le calendrier et l’historique.

| Objectif | Mode | Champs à ajouter à `day` et `reason` |
| --- | --- | --- |
| Annuler la journée | `cancel` par défaut | Aucun |
| Annuler plusieurs jours | `cancel` | `last_day` inclus |
| Remplacer les horaires du jour | `replace` | `start` et `end` |
| Ajouter un créneau | `add` | `start` et `end` |

Les créneaux commencent au plus tôt à 03:00 et se terminent le même jour, en heure de Paris. Une annulation sur la journée entière reste prioritaire sur les créneaux.

#### Annuler une journée sans horaires

Le lundi 11 janvier, tous les cours sont annulés. Le planning habituel reprend le lendemain.

```yaml
action: soluverde_school_calendar.add_exception
target:
  entity_id: calendar.alex_school_exceptions
data:
  day: "2027-01-11"
  reason: "Grève"
```

#### Annuler les cours d’aujourd’hui

Home Assistant calcule la date à l’exécution. Cet exemple suppose que son fuseau horaire est Europe/Paris.

```yaml
action: soluverde_school_calendar.add_exception
target:
  entity_id: calendar.alex_school_exceptions
data:
  day: "{{ now().date().isoformat() }}"
  reason: "Absence"
```

#### Annuler plusieurs jours consécutifs

L’annulation couvre les 18, 19 et 20 janvier. Ne renseignez ni `start` ni `end`.

```yaml
action: soluverde_school_calendar.add_exception
target:
  entity_id: calendar.alex_school_exceptions
data:
  mode: "cancel"
  day: "2027-01-18"
  last_day: "2027-01-20"
  reason: "Fermeture de l’établissement"
```

#### Conserver uniquement les cours du matin

Le 21 janvier, ce créneau remplace toute la journée. Pour une absence l’après-midi, indiquez les heures où l’enfant **a cours**.

```yaml
action: soluverde_school_calendar.add_exception
target:
  entity_id: calendar.alex_school_exceptions
data:
  mode: "replace"
  day: "2027-01-21"
  reason: "Matinée uniquement"
  start: "08:25:00"
  end: "11:35:00"
```

#### Ajouter un cours le samedi

Le samedi 9 janvier, l’atelier s’ajoute aux cours éventuels. L’action ajoute elle-même le signe `+` au titre.

```yaml
action: soluverde_school_calendar.add_exception
target:
  entity_id: calendar.alex_school_exceptions
data:
  mode: "add"
  day: "2027-01-09"
  reason: "Atelier"
  start: "09:00:00"
  end: "11:00:00"
```

#### Supprimer une seule exception

Dans **Developer tools → States**, recherchez le calendrier. Vérifiez le titre et la date avant de copier l’attribut `uid` à la place de la valeur ci-dessous. Cet attribut désigne l’événement en cours ou le prochain. Pour un autre événement, ouvrez-le directement dans **Calendar**.

```yaml
action: soluverde_school_calendar.remove_exception
target:
  entity_id: calendar.alex_school_exceptions
data:
  uid: "REMPLACER_PAR_UID"
```

#### Effacer toutes les exceptions d’un enfant

**Attention, cette action supprime toutes les exceptions passées et futures du calendrier ciblé.** Vérifiez l’identifiant avant de confirmer. Les horaires hebdomadaires et l’alternance A/B sont conservés.

```yaml
action: soluverde_school_calendar.clear_exceptions
target:
  entity_id: calendar.alex_school_exceptions
data:
  confirm: true
```

## Sources du calendrier

Quatre capteurs indiquent les jours fériés et ponts scolaires officiels
pour aujourd’hui et demain. Un pont dont les deux dates sont identiques dure
un jour. Les intervalles plus longs excluent la date de fin et peuvent
coïncider avec un jour férié. Le capteur de vacances utilisé par Heating
Manager reste indépendant.

Dans **Settings → Devices & services → SoluVerde – School Calendar → Configure**,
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

L’ancien capteur « Données périmées » surveille désormais le calendrier scolaire
seul. Si vous utilisiez une version précédente de la bêta 2, combinez les deux
alertes avec **OU** pour continuer à surveiller les deux sources.

## Installation manuelle

1. Copiez le dossier `custom_components/soluverde_school_calendar` au même
   emplacement sous le répertoire de configuration de HA. Redémarrez Home Assistant.
2. Ouvrez **Settings → Devices & services → Add integration → SoluVerde – School Calendar**.
3. Saisissez un nom unique puis cliquez sur **Submit**. Sur l’écran suivant, sélectionnez une académie et choisissez un horaire proposé pour chaque jour ou saisissez le vôtre. Laissez les jours sans cours vides. Utilisez **Add service** pour un autre enfant et **Configure** pour modifier un profil.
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
