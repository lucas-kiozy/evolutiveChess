"""Cada versão joga com a própria busca oficial (S4.4 da revisão de 2026-12-21)."""

from luna.avaliacao_ampla import TABELAS
from luna.player import player_from_version
from luna.promotion import LEGACY_OFFICIAL_FLAGS, OFFICIAL_SEARCH_FLAGS, official_search
from luna.versions import LunaVersion, load_version


def _flags(config) -> dict:
    return {k: getattr(config, k) for k in LEGACY_OFFICIAL_FLAGS}


DA_V11 = {"lmr_log": False, "late_prune": False}
DA_V10 = {"futility": False, "stable_drop": False, "native": False, **DA_V11}


def test_luna_v11_joga_com_a_busca_nova_e_as_correcoes_por_casa():
    version = load_version("luna-v11")
    assert version.official_flags() == {"null_move": True, **OFFICIAL_SEARCH_FLAGS}
    player = player_from_version("luna-v11", time_limit=0)
    assert _flags(player.searcher.config) == version.official_flags()
    antes = load_version("luna-v10").genome
    novos = {k for k, v in version.genome.ampla.items() if antes.ampla.get(k) != v}
    assert version.genome.genes == antes.genes
    assert novos == {*TABELAS, "vez_mj", "vez_f"}


def test_luna_v10_continua_sem_as_podas_da_v11_e_com_os_pesos_da_v9():
    version = load_version("luna-v10")
    assert version.official_flags() == {"null_move": True, **OFFICIAL_SEARCH_FLAGS, **DA_V11}
    player = player_from_version("luna-v10", time_limit=0)
    assert _flags(player.searcher.config) == version.official_flags()
    antes = load_version("luna-v9").genome
    assert (version.genome.genes, version.genome.ampla) == (antes.genes, antes.ampla)


def test_luna_v9_continua_sem_a_poda_e_sem_o_c():
    version = load_version("luna-v9")
    assert version.official_flags() == {"null_move": True, **OFFICIAL_SEARCH_FLAGS, **DA_V10}
    player = player_from_version("luna-v9", time_limit=0)
    assert _flags(player.searcher.config) == version.official_flags()


def test_luna_v8_continua_sem_o_resgate():
    flags = load_version("luna-v8").official_flags()
    assert flags == {"null_move": True, **OFFICIAL_SEARCH_FLAGS, **DA_V10, "rescue": False}


def test_luna_v7_continua_com_a_busca_com_que_foi_medida():
    """O ``busca_oficial`` da v7 não cita as opções da v8: elas ficam desligadas."""
    version = load_version("luna-v7")
    ligadas = {k for k, v in version.official_flags().items() if v}
    assert ligadas == {"null_move", "lmr", "pvs", "keep_tables", "qs_see"}
    player = player_from_version("luna-v7", time_limit=0)
    assert _flags(player.searcher.config) == version.official_flags()


def test_luna_v8_tem_os_pesos_da_luna_v7():
    assert load_version("luna-v8").genome.genes == load_version("luna-v7").genome.genes


def test_versao_antiga_joga_com_a_busca_de_antes_da_v7():
    version = load_version("luna-v6.2")
    assert version.official_search is None
    assert version.official_flags() == LEGACY_OFFICIAL_FLAGS
    player = player_from_version("luna-v6.2", time_limit=0)
    assert _flags(player.searcher.config) == LEGACY_OFFICIAL_FLAGS


def test_busca_oficial_vai_e_volta_no_json():
    version = load_version("luna-v8")
    again = LunaVersion.from_dict(version.to_dict())
    assert again.official_search == version.official_search
    assert "busca_oficial" not in load_version("luna-v6.2").to_dict()


def test_official_search_sem_flags_usa_as_atuais():
    assert _flags(official_search()) == {"null_move": True, **OFFICIAL_SEARCH_FLAGS}
    assert _flags(official_search(flags=LEGACY_OFFICIAL_FLAGS)) == LEGACY_OFFICIAL_FLAGS
