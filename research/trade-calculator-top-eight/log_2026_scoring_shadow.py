"""Exact-key 2026 LOG non-kicker scoring shadow. Nothing imports this into production."""
from decimal import Decimal, InvalidOperation

EXPECTED = {
    'pass_yd': '0.04', 'pass_td':'4', 'pass_2pt':'2','pass_int':'-2',
    'rush_yd':'0.1','rush_att':'0.2','rush_td':'6','rush_2pt':'2',
    'rec_yd':'0.1','rec':'0.5','rec_td':'6','rec_2pt':'2',
    'fum_lost':'-2','fum_rec_td':'6',
    'idp_tkl_solo':'1.5','idp_tkl_ast':'0.75','idp_tkl_loss':'2','idp_sack':'3',
    'idp_qb_hit':'2','idp_int':'6','idp_fum_rec':'4','idp_ff':'3','idp_safe':'3',
    'idp_blk_kick':'6','idp_def_td':'6','idp_pass_def':'3','idp_tkl':'0',
    'st_td':'6','st_ff':'3','st_fum_rec':'3',
    'bonus_pass_yd_300':'2','bonus_pass_yd_400':'3',
    'bonus_rush_yd_100':'2','bonus_rush_yd_200':'3','bonus_rec_yd_100':'2','bonus_rec_yd_200':'3',
    'bonus_tkl_10p':'2','bonus_sack_2p':'2','idp_pass_def_3p':'2',
}
BONUS_KEYS = frozenset(k for k in EXPECTED if k.startswith('bonus_')) | {'idp_pass_def_3p'}
BASE_KEYS = tuple(k for k in EXPECTED if k not in BONUS_KEYS)
KNOWN_UNUSED = frozenset(
    'sack int fum_rec pts_allow_1_6 pts_allow_7_13 pts_allow_0 pts_allow_14_20 pts_allow_21_27 pts_allow_28_34 pts_allow_35p '
    'fgm_40_49 fgm_30_39 fgm_20_29 fgm_0_19 fgm_50p fgmiss fgmiss_0_19 fgmiss_20_29 '
    'fgmiss_30_39 fgmiss_40_49 fgmiss_50p xpm xpmiss ff def_st_fum_rec def_st_ff def_st_td def_td safe blk_kick fum'.split()
)
D = Decimal
def decimal(value):
    if isinstance(value,bool):
        raise ValueError('boolean is not a scoring observation')
    try:
        n=D(str(value))
    except (InvalidOperation, ValueError) as ex:
        raise ValueError('invalid numeric scoring observation') from ex
    if not n.is_finite():
        raise ValueError('non-finite scoring observation')
    return n

def assert_settings(settings):
    for key,value in EXPECTED.items():
        if key not in settings or decimal(settings[key])!=D(value):
            raise ValueError(f'Scoring profile differs from pinned LOG 2026: {key}')
    for key,value in settings.items():
        if key not in EXPECTED and key not in KNOWN_UNUSED and decimal(value)!=0:
            raise ValueError(f'Unreviewed nonzero scoring setting: {key}')

def score_player(stats,settings):
    """Use exact individual events, never fallback to overlapping DST event keys."""
    assert_settings(settings)
    s=lambda k:decimal(stats[k]) if k in stats else D(0)
    result=sum((s(k)*D(EXPECTED[k]) for k in BASE_KEYS),D(0))
    for prefix,metric,lo,hi in [('pass','pass_yd',300,400),('rush','rush_yd',100,200),('rec','rec_yd',100,200)]:
        value=s(metric)
        if value>=hi:result+=D(EXPECTED[f'bonus_{prefix}_yd_{hi}'])
        elif value>=lo:result+=D(EXPECTED[f'bonus_{prefix}_yd_{lo}'])
    for key,hit in [
        ('bonus_tkl_10p',s('idp_tkl_solo')+s('idp_tkl_ast')>=10),
        ('bonus_sack_2p',s('idp_sack')>=2),
        ('idp_pass_def_3p',s('idp_pass_def')>=3),
    ]:
        if hit:result+=D(EXPECTED[key])
    return result
