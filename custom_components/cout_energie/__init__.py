"""Coût énergie : statistiques de coût en euros pour l'onglet Énergie.

Pour chaque source déclarée (une statistique de consommation existante, par
exemple importée par une intégration Enedis ou de fournisseur d'eau), calcule
une statistique externe « cout_energie:<cle> » en EUR, à partir d'un fichier de
tarifs (une ligne par changement de prix, abonnement compris).
"""
from __future__ import annotations

from datetime import datetime, timezone
import logging

import voluptuous as vol
import yaml

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import StatisticData, StatisticMetaData
from homeassistant.components.recorder.statistics import (
    async_add_external_statistics,
    statistics_during_period,
)
from homeassistant.core import HomeAssistant, ServiceCall
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.event import async_call_later, async_track_time_change
import homeassistant.util.dt as dt_util

_LOGGER = logging.getLogger(__name__)
DOMAIN = "cout_energie"

SOURCE_SCHEMA = vol.Schema({
    vol.Required("cle"): cv.slug,
    vol.Required("statistique"): cv.string,
    vol.Optional("nom"): cv.string,
    vol.Optional("facteur", default=1.0): vol.Coerce(float),
})
CONFIG_SCHEMA = vol.Schema({
    DOMAIN: vol.Schema({
        vol.Required("sources"): vol.All(cv.ensure_list, [SOURCE_SCHEMA]),
        vol.Optional("fichier", default="tarifs_energie.yaml"): cv.string,
        vol.Optional("heures", default=[12, 18]): vol.All(cv.ensure_list, [vol.Range(0, 23)]),
    })
}, extra=vol.ALLOW_EXTRA)


def _metadata(cle: str, nom: str) -> StatisticMetaData:
    meta = {
        "has_mean": False,
        "has_sum": True,
        "name": nom,
        "source": DOMAIN,
        "statistic_id": f"{DOMAIN}:{cle}",
        "unit_of_measurement": "EUR",
    }
    try:
        from homeassistant.components.recorder.models import StatisticMeanType

        meta["mean_type"] = StatisticMeanType.NONE
    except ImportError:
        pass
    meta["unit_class"] = None
    return meta


def _lire_tarifs(chemin: str) -> dict:
    with open(chemin, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _calcul(hass: HomeAssistant, stat_id: str, facteur: float, periodes: list) -> list:
    periodes = sorted(periodes, key=lambda p: str(p["debut"]))
    lignes = statistics_during_period(
        hass, datetime(2015, 1, 1, tzinfo=timezone.utc), None, {stat_id}, "hour", None, {"change"},
    ).get(stat_id, [])
    stats, cumul, jours = [], 0.0, set()
    for ligne in lignes:
        debut = ligne["start"]
        if not isinstance(debut, datetime):
            debut = dt_util.utc_from_timestamp(debut)
        jour = dt_util.as_local(debut).date().isoformat()
        tarif = periodes[0]
        for p in periodes:
            if str(p["debut"]) <= jour:
                tarif = p
        cumul += float(ligne.get("change") or 0) * facteur * float(tarif["prix"])
        if jour not in jours:  # abonnement : une part par jour
            jours.add(jour)
            cumul += float(tarif.get("abonnement_mois") or 0) * 12 / 365
        stats.append(StatisticData(start=debut, state=round(cumul, 4), sum=round(cumul, 4)))
    return stats


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    conf = config[DOMAIN]
    chemin = hass.config.path(conf["fichier"])

    async def _maj(*_args) -> None:
        try:
            tarifs = await hass.async_add_executor_job(_lire_tarifs, chemin)
        except Exception as err:  # noqa: BLE001
            _LOGGER.error("Lecture de %s impossible : %s", chemin, err)
            return
        for src in conf["sources"]:
            cle = src["cle"]
            if not tarifs.get(cle):
                _LOGGER.warning("Aucun tarif « %s » dans %s", cle, chemin)
                continue
            stats = await get_instance(hass).async_add_executor_job(
                _calcul, hass, src["statistique"], src["facteur"], tarifs[cle]
            )
            if stats:
                nom = src.get("nom") or f"Coût {cle}"
                async_add_external_statistics(hass, _metadata(cle, nom), stats)
                _LOGGER.info("%s : %d lignes, total %.2f €", nom, len(stats), stats[-1]["sum"])

    async def _service(_call: ServiceCall) -> None:
        await _maj()

    hass.services.async_register(DOMAIN, "recalculer", _service)
    for h in conf["heures"]:
        async_track_time_change(hass, _maj, hour=h, minute=41, second=0)
    async_call_later(hass, 120, _maj)
    return True
