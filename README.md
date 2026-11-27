# Coût énergie (€) — Home Assistant

Affiche le **coût en euros** dans le tableau de bord **Énergie** de Home Assistant, pour des consommations qui ne sont disponibles que sous forme de **statistiques importées** (par exemple Linky via une intégration Enedis, ou l'eau via une intégration de fournisseur).

Home Assistant ne sait calculer le coût automatiquement que pour des capteurs ; pour une statistique externe, il faut lui fournir une statistique de coût. Cette intégration la calcule à partir d'un **fichier de tarifs** (une ligne par changement de prix, abonnement compris) et la recalcule deux fois par jour.

## Installation (HACS)

1. HACS → Intégrations → ⋮ → **Dépôts personnalisés** → ajoutez `https://github.com/SteevenR/ha-cout-energie`, catégorie *Intégration*.
2. Installez **Coût énergie (€)** et redémarrez Home Assistant.

## Configuration

Dans `configuration.yaml` :

```yaml
cout_energie:
  # fichier: tarifs_energie.yaml   # par défaut, dans le dossier de configuration
  # heures: [12, 18]               # heures de recalcul (minute 41)
  sources:
    - cle: electricite
      nom: Coût électricité
      statistique: enedis:consommation_electricite   # la statistique de consommation existante (kWh)
    - cle: eau
      nom: Coût eau
      statistique: monfournisseur:consommation_eau   # en litres…
      facteur: 0.001                                 # …convertis en m³ pour un prix au m³
```

Copiez ensuite [`tarifs_energie.example.yaml`](tarifs_energie.example.yaml) dans votre dossier de configuration sous le nom `tarifs_energie.yaml` et mettez-y vos prix **TTC** :

```yaml
electricite:  # €/kWh, abonnement en €/mois
  - {debut: 2025-02-01, prix: 0.2016, abonnement_mois: 15.65}
  - {debut: 2025-08-01, prix: 0.1952, abonnement_mois: 19.02}
```

Chaque ligne s'applique à partir de sa date `debut` ; l'abonnement est réparti jour par jour. Les jours antérieurs à la première ligne utilisent la première ligne.

Redémarrez, puis dans **Paramètres → Tableaux de bord → Énergie**, pour chaque source, choisissez « Utiliser une entité suivant le coût total » et sélectionnez la statistique **`cout_energie:<cle>`**.

Après une modification du fichier de tarifs : action **`cout_energie.recalculer`** (ou attendre le prochain recalcul).

## Limites

- Un prix unique par période (pas d'heures pleines / heures creuses).
- Le coût est une estimation à partir de vos prix : de petites différences avec les factures (taxes locales, arrondis, dates de relève) sont normales.

## Licence

MIT — voir [LICENSE](LICENSE).
