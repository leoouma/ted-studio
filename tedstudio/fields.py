"""Extra PES 2021 player/team fields, nationalities, game-OVR estimate and faces.

Field positions follow the TEditor layout (the same map TED Tool v1.0 ships); every
offset here is relative to the start of a 312-byte player record unless noted.
"""
import random

from .tedcore import rbits, wbits, rstr, wstr, POS, TEAM, COACH, TAC

# ------------------------------------------------------------------ nationalities (TEditor ids)
COUNTRIES = {
    1: 'Afghanistan', 2: 'Bahrain', 3: 'Bangladesh', 4: 'Bhutan',
    5: 'Brunei Darussalam', 6: 'Cambodia', 7: 'China PR', 8: 'Hong Kong',
    9: 'India', 10: 'Indonesia', 11: 'IR Iran', 12: 'Iraq',
    13: 'Japan', 14: 'Jordan', 15: 'Korea DPR', 16: 'Korea Republic',
    17: 'Kuwait', 18: 'Laos', 19: 'Lebanon', 20: 'Macau',
    21: 'Malaysia', 22: 'Maldives', 23: 'Mongolia', 24: 'Myanmar',
    25: 'Nepal', 26: 'Oman', 27: 'Pakistan', 28: 'Palestine',
    29: 'Philippines', 30: 'Qatar', 31: 'Saudi Arabia', 32: 'Singapore',
    33: 'Sri Lanka', 34: 'Syria', 36: 'Thailand', 37: 'United Arab Emirates',
    38: 'Vietnam', 39: 'Yemen', 40: 'Kyrgyz Republic', 41: 'Tajikistan',
    42: 'Turkmenistan', 43: 'Timor-Leste', 44: 'Algeria', 45: 'Angola',
    46: 'Benin', 47: 'Botswana', 48: 'Burkina Faso', 49: 'Burundi',
    50: 'Cameroon', 51: 'Cape Verde', 52: 'Central African Republic', 53: 'Chad',
    54: 'Comoros', 55: 'Congo DR', 56: "Côte d'Ivoire", 57: 'Djibouti',
    58: 'Egypt', 59: 'Equatorial Guinea', 60: 'Eritrea', 61: 'Ethiopia',
    62: 'Gabon', 63: 'Gambia', 64: 'Ghana', 65: 'Guinea',
    66: 'Guinea-Bissau', 67: 'Kenya', 68: 'Lesotho', 69: 'Liberia',
    70: 'Libya', 71: 'Madagascar', 72: 'Malawi', 73: 'Mali',
    74: 'Mauritania', 75: 'Mauritius', 76: 'Morocco', 77: 'Mozambique',
    78: 'Namibia', 79: 'Niger', 80: 'Nigeria', 81: 'Rwanda',
    82: 'São Tomé and Príncipe', 83: 'Senegal', 84: 'Seychelles', 85: 'Sierra Leone',
    86: 'Somalia', 87: 'South Africa', 88: 'Sudan', 89: 'Eswatini',
    90: 'Tanzania', 91: 'Togo', 92: 'Tunisia', 93: 'Uganda',
    94: 'Zambia', 95: 'Zimbabwe', 98: 'Congo', 103: 'Anguilla',
    104: 'Antigua and Barbuda', 105: 'Aruba', 106: 'Bahamas', 107: 'Barbados',
    108: 'Belize', 109: 'Bermuda', 110: 'Canada', 111: 'Cayman Islands',
    112: 'Costa Rica', 113: 'Cuba', 114: 'Dominica', 115: 'Dominican Republic',
    116: 'El Salvador', 117: 'Grenada', 119: 'Guatemala', 120: 'Haiti',
    121: 'Honduras', 122: 'Jamaica', 124: 'Mexico', 125: 'Montserrat',
    127: 'Nicaragua', 128: 'Panama', 129: 'Puerto Rico', 130: 'Saint Kitts and Nevis',
    131: 'Saint Lucia', 132: 'Saint Vincent and the Grenadines', 133: 'Trinidad and Tobago', 134: 'Turks and Caicos Islands',
    135: 'USA', 136: 'British Virgin Islands', 137: 'US Virgin Islands', 138: 'French Guiana',
    139: 'Suriname', 140: 'Curaçao', 144: 'Argentina', 145: 'Bolivia',
    146: 'Brazil', 147: 'Chile', 148: 'Colombia', 149: 'Ecuador',
    150: 'Paraguay', 151: 'Peru', 152: 'Uruguay', 153: 'Venezuela',
    159: 'Guyana', 161: 'American Samoa', 162: 'Australia', 163: 'Cook Islands',
    164: 'Fiji', 165: 'New Caledonia', 166: 'New Zealand', 167: 'Papua New Guinea',
    168: 'Samoa', 169: 'Solomon Islands', 170: 'Tahiti', 171: 'Tonga',
    172: 'Vanuatu', 176: 'Guam', 184: 'Palau', 189: 'Israel',
    190: 'Turkey', 191: 'Albania', 192: 'Andorra', 193: 'Armenia',
    194: 'Austria', 195: 'Azerbaijan', 196: 'Belarus', 197: 'Belgium',
    198: 'Bosnia and Herzegovina', 199: 'Bulgaria', 200: 'Croatia', 201: 'Cyprus',
    202: 'Czech Republic', 203: 'Denmark', 204: 'England', 205: 'Estonia',
    206: 'Faroe Islands', 207: 'Finland', 208: 'France', 209: 'Georgia',
    210: 'Germany', 211: 'Greece', 212: 'Hungary', 213: 'Iceland',
    214: 'Republic of Ireland', 215: 'Italy', 216: 'Kazakhstan', 217: 'Latvia',
    218: 'Liechtenstein', 219: 'Lithuania', 220: 'Luxembourg', 221: 'North Macedonia',
    222: 'Malta', 223: 'Moldova', 224: 'Netherlands', 225: 'Northern Ireland',
    226: 'Norway', 227: 'Poland', 228: 'Portugal', 229: 'Romania',
    230: 'Russia', 231: 'San Marino', 232: 'Scotland', 234: 'Slovakia',
    235: 'Slovenia', 236: 'Spain', 237: 'Sweden', 238: 'Switzerland',
    239: 'Ukraine', 240: 'Uzbekistan', 241: 'Wales', 245: 'Gibraltar',
    250: 'Monaco', 260: '- Others', 298: 'Chinese Taipei', 303: 'Serbia',
    304: 'Montenegro', 311: 'Kosovo', 312: 'South Sudan',
}
# ISO 3166 alpha-3 codes (KEN, GHA, COD...) -> TEditor country id
ISO3 = {'ABW': 105, 'AFG': 1, 'AGO': 45, 'AIA': 103, 'ALB': 191, 'AND': 192, 'ARE': 37, 'ARG': 144, 'ARM': 193, 'ASM': 161, 'ATG': 104, 'AUS': 162, 'AUT': 194, 'AZE': 195, 'BDI': 49, 'BEL': 197, 'BEN': 46, 'BFA': 48, 'BGD': 3, 'BGR': 199, 'BHR': 2, 'BHS': 106, 'BIH': 198, 'BLR': 196, 'BLZ': 108, 'BMU': 109, 'BOL': 145, 'BRA': 146, 'BRB': 107, 'BRN': 5, 'BTN': 4, 'BWA': 47, 'CAF': 52, 'CAN': 110, 'CHE': 238, 'CHL': 147, 'CHN': 7, 'CIV': 56, 'CMR': 50, 'COD': 55, 'COG': 98, 'COK': 163, 'COL': 148, 'COM': 54, 'CPV': 51, 'CRI': 112, 'CUB': 113, 'CUW': 140, 'CYM': 111, 'CYP': 201, 'CZE': 202, 'DEU': 210, 'DJI': 57, 'DMA': 114, 'DNK': 203, 'DOM': 115, 'DZA': 44, 'ECU': 149, 'EGY': 58, 'ERI': 60, 'ESP': 236, 'EST': 205, 'ETH': 61, 'FIN': 207, 'FJI': 164, 'FRA': 208, 'FRO': 206, 'GAB': 62, 'GEO': 209, 'GHA': 64, 'GIB': 245, 'GIN': 65, 'GMB': 63, 'GNB': 66, 'GNQ': 59, 'GRC': 211, 'GRD': 117, 'GTM': 119, 'GUF': 138, 'GUM': 176, 'GUY': 159, 'HKG': 8, 'HND': 121, 'HRV': 200, 'HTI': 120, 'HUN': 212, 'IDN': 10, 'IND': 9, 'IRL': 214, 'IRN': 11, 'IRQ': 12, 'ISL': 213, 'ISR': 189, 'ITA': 215, 'JAM': 122, 'JOR': 14, 'JPN': 13, 'KAZ': 216, 'KEN': 67, 'KGZ': 40, 'KHM': 6, 'KNA': 130, 'KOR': 16, 'KWT': 17, 'LAO': 18, 'LBN': 19, 'LBR': 69, 'LBY': 70, 'LCA': 131, 'LIE': 218, 'LKA': 33, 'LSO': 68, 'LTU': 219, 'LUX': 220, 'LVA': 217, 'MAC': 20, 'MAR': 76, 'MCO': 250, 'MDA': 223, 'MDG': 71, 'MDV': 22, 'MEX': 124, 'MKD': 221, 'MLI': 73, 'MLT': 222, 'MMR': 24, 'MNE': 304, 'MNG': 23, 'MOZ': 77, 'MRT': 74, 'MSR': 125, 'MUS': 75, 'MWI': 72, 'MYS': 21, 'NAM': 78, 'NCL': 165, 'NER': 79, 'NGA': 80, 'NIC': 127, 'NLD': 224, 'NOR': 226, 'NPL': 25, 'NZL': 166, 'OMN': 26, 'PAK': 27, 'PAN': 128, 'PER': 151, 'PHL': 29, 'PLW': 184, 'PNG': 167, 'POL': 227, 'PRI': 129, 'PRK': 15, 'PRT': 228, 'PRY': 150, 'PSE': 28, 'PYF': 170, 'QAT': 30, 'ROU': 229, 'RUS': 230, 'RWA': 81, 'SAU': 31, 'SDN': 88, 'SEN': 83, 'SGP': 32, 'SLB': 169, 'SLE': 85, 'SLV': 116, 'SMR': 231, 'SOM': 86, 'SRB': 303, 'SSD': 312, 'STP': 82, 'SUR': 139, 'SVK': 234, 'SVN': 235, 'SWE': 237, 'SWZ': 89, 'SYC': 84, 'SYR': 34, 'TCA': 134, 'TCD': 53, 'TGO': 91, 'THA': 36, 'TJK': 41, 'TKM': 42, 'TLS': 43, 'TON': 171, 'TTO': 133, 'TUN': 92, 'TUR': 190, 'TWN': 298, 'TZA': 90, 'UGA': 93, 'UKR': 239, 'URY': 152, 'USA': 135, 'UZB': 240, 'VCT': 132, 'VEN': 153, 'VGB': 136, 'VIR': 137, 'VNM': 38, 'VUT': 172, 'WSM': 168, 'YEM': 39, 'ZAF': 87, 'ZMB': 94, 'ZWE': 95}
# FIFA codes that differ from ISO (RSA, ZIM, TAN, NIG...)
FIFA3 = {'ENG': 204, 'SCO': 232, 'WAL': 241, 'NIR': 225, 'RSA': 87, 'ZIM': 95, 'ZAM': 94, 'TAN': 90,
         'NIG': 79, 'GAM': 63, 'SUD': 88, 'ANG': 45, 'ALG': 44, 'MAR': 76, 'TOG': 91, 'GUI': 65,
         'MAD': 71, 'MTN': 74, 'BOT': 47, 'LES': 68, 'CTA': 52, 'CHA': 53, 'EQG': 59, 'CGO': 98,
         'CPV': 51, 'COM': 54, 'SEY': 84, 'MRI': 75, 'MWI': 72, 'GER': 210, 'NED': 224, 'POR': 228,
         'SUI': 238, 'DEN': 203, 'CRO': 200, 'GRE': 211, 'BUL': 199, 'KSA': 31, 'UAE': 37, 'GBR': 204}


def _plain(t):
    import unicodedata
    return unicodedata.normalize('NFKD', str(t)).encode('ascii', 'ignore').decode().strip().lower()


COUNTRY_BY_NAME = {_plain(v): k for k, v in COUNTRIES.items()}
COUNTRY_BY_NAME.update({c.lower(): k for c, k in ISO3.items()})
COUNTRY_BY_NAME.update({c.lower(): k for c, k in FIFA3.items()})
COUNTRY_BY_NAME.update({'ivory coast': 56, "cote d'ivoire": 56, 'dr congo': 55, 'drc': 55, 'congo dr': 55,
                        'democratic republic of the congo': 55, 'congo-kinshasa': 55, 'congo-brazzaville': 98,
                        'republic of the congo': 98, 'congo republic': 98, 'the gambia': 63,
                        'united states': 135, 'united kingdom': 204, 'ireland': 214, 'south korea': 16,
                        'north korea': 15, 'iran': 11, 'china': 7, 'czechia': 202, 'turkiye': 190,
                        'swaziland': 89, 'cabo verde': 51, 'sao tome': 82, 'tza': 90})


def country_id(text, default=None):
    t = str(text or '').strip().lower()
    if not t:
        return default
    if t.isdigit():
        return int(t)
    return COUNTRY_BY_NAME.get(t, COUNTRY_BY_NAME.get(_plain(t), default))


def country_label(cid):
    return COUNTRIES.get(cid, 'Country %d' % cid)


COUNTRY_CHOICES = sorted(COUNTRIES.values())

# ------------------------------------------------------------------ player fields: (byte, bit, nbits, add)
# add: stored value + add = displayed value
FIELDS = {
    'country': (8, 0, 16, 0),
    'form': (31, 4, 3, 1),               # 1-8
    'weakFootUsage': (15, 6, 2, 1),      # 1-4
    'weakFootAccuracy': (39, 6, 2, 1),   # 1-4
    'injuryResistance': (40, 7, 2, 1),   # 1-3
    'reputation': (35, 4, 3, 1),         # 1-8
    'strongerFoot': (47, 5, 1, 0),       # 0 right, 1 left
    'playingStyle': (34, 2, 5, 0),
    'skin': (252 + 33, 0, 4, 0),         # appearance block
    'bootsId': (244, 4, 14, 0),
    'gloveId': (246, 2, 14, 0),
}
FIELD_LIMITS = {'form': (1, 8), 'weakFootUsage': (1, 4), 'weakFootAccuracy': (1, 4),
                'injuryResistance': (1, 3), 'reputation': (1, 8)}
PLAYING_STYLES = ['None', 'Goal Poacher', 'Dummy Runner', 'Fox in the Box', 'Target Man', 'Creative Playmaker',
                  'Prolific Winger', 'Roaming Flank', 'Cross Specialist', 'Classic No. 10', 'Hole Player',
                  'Box-to-Box', 'The Destroyer', 'Orchestrator', 'Anchor Man', 'Offensive Full-back',
                  'Full-back Finisher', 'Defensive Full-back', 'Build Up', 'Extra Frontman',
                  'Offensive Goalkeeper', 'Defensive Goalkeeper']
DEFAULT_STYLE = {'GK': 21, 'CB': 12, 'LB': 17, 'RB': 17, 'DMF': 14, 'CMF': 11, 'LMF': 7, 'RMF': 7,
                 'AMF': 9, 'LWF': 6, 'RWF': 6, 'SS': 3, 'CF': 1}

# skill cards and COM playing styles: name -> (byte, bit)
SKILLS = [('Scissors Feint', 48, 6), ('Double Touch', 48, 7), ('Flip Flap', 49, 0), ('Marseille Turn', 49, 1),
          ('Sombrero', 49, 2), ('Cross Over Turn', 49, 3), ('Cut Behind & Turn', 49, 4), ('Scotch Move', 49, 5),
          ('Step On Skill Control', 49, 6), ('Heading', 49, 7), ('Long Range Drive', 50, 0),
          ('Chip Shot Control', 50, 1), ('Long Range Shooting', 50, 2), ('Knuckle Shot', 50, 3),
          ('Dipping Shot', 50, 4), ('Rising Shot', 50, 5), ('Acrobatic Finishing', 50, 6), ('Heel Trick', 50, 7),
          ('First-time Shot', 51, 0), ('One-touch Pass', 51, 1), ('Through Passing', 51, 2),
          ('Weighted Pass', 51, 3), ('Pinpoint Crossing', 51, 4), ('Outside Curler', 51, 5), ('Rabona', 51, 6),
          ('No Look Pass', 51, 7), ('Low Lofted Pass', 52, 0), ('GK Low Punt', 52, 1), ('GK High Punt', 52, 2),
          ('Long Throw', 52, 3), ('GK Long Throw', 52, 4), ('Penalty Specialist', 52, 5),
          ('GK Penalty Saver', 52, 6), ('Gamesmanship', 52, 7), ('Man Marking', 53, 0), ('Track Back', 53, 1),
          ('Interception', 53, 2), ('Acrobatic Clear', 53, 3), ('Captaincy', 53, 4), ('Super-sub', 53, 5),
          ('Fighting Spirit', 53, 6)]
COM_STYLES = [('Trickster', 47, 7), ('Mazing Run', 48, 0), ('Speeding Bullet', 48, 1), ('Incisive Run', 48, 2),
              ('Long Ball Expert', 48, 3), ('Early Cross', 48, 4), ('Long Ranger', 48, 5)]

STAT_LABELS = [('attackingProwess', 'Offensive Awareness'), ('ballControl', 'Ball Control'),
               ('dribbling', 'Dribbling'), ('tightPossession', 'Tight Possession'), ('lowPass', 'Low Pass'),
               ('loftedPass', 'Lofted Pass'), ('finishing', 'Finishing'), ('headingAbility', 'Heading'),
               ('placeKicking', 'Place Kicking'), ('curl', 'Curl'), ('speed', 'Speed'),
               ('acceleration', 'Acceleration'), ('kickingPower', 'Kicking Power'), ('jump', 'Jump'),
               ('physicalContact', 'Physical Contact'), ('balance', 'Balance'), ('stamina', 'Stamina'),
               ('defensiveProwess', 'Defensive Awareness'), ('ballWinning', 'Ball Winning'),
               ('aggression', 'Aggression'), ('gkAwareness', 'GK Awareness'), ('gkCatching', 'GK Catching'),
               ('gkClearing', 'GK Clearing'), ('gkReflexes', 'GK Reflexes'), ('gkReach', 'GK Reach')]

# position proficiency: 2 bits each, 0 = C, 1 = B, 2 = A
POS_RATING_BITS = {'GK': (40, 13), 'CB': (40, 15), 'LB': (40, 17), 'RB': (40, 19), 'DMF': (40, 21),
                   'CMF': (40, 23), 'LMF': (40, 25), 'RMF': (40, 27), 'AMF': (40, 29), 'RWF': (44, 0),
                   'SS': (44, 2), 'CF': (44, 4), 'LWF': (44, 20)}
PROF = ['C', 'B', 'A']


def get(p, key):
    o, b, n, add = FIELDS[key]
    return rbits(p.rec, o, b, n) + add


def put(p, key, value):
    o, b, n, add = FIELDS[key]
    lo, hi = FIELD_LIMITS.get(key, (add, add + (1 << n) - 1))
    wbits(p.rec, o, b, n, max(lo, min(hi, int(value))) - add)


def get_flag(p, byte, bit):
    return bool(rbits(p.rec, byte, bit, 1))


def put_flag(p, byte, bit, on):
    wbits(p.rec, byte, bit, 1, 1 if on else 0)


def pos_rating(p, pos):
    o, b = POS_RATING_BITS[pos]
    return min(2, rbits(p.rec, o, b, 2))


def set_pos_rating(p, pos, v):
    o, b = POS_RATING_BITS[pos]
    wbits(p.rec, o, b, 2, v)


# ------------------------------------------------------------------ estimated in-game overall
# The game computes OVR from stats + position; this is TED Tool's calibrated weighted estimate (±2-3).
_OVR_W = {
    'gk': {'gkAwareness': .25, 'gkCatching': .20, 'gkClearing': .15, 'gkReflexes': .25, 'gkReach': .15},
    'df': {'defensiveProwess': .25, 'ballWinning': .20, 'aggression': .08, 'physicalContact': .10,
           'headingAbility': .10, 'jump': .07, 'speed': .08, 'acceleration': .05, 'stamina': .07},
    'dm': {'defensiveProwess': .20, 'ballWinning': .15, 'lowPass': .12, 'ballControl': .10,
           'physicalContact': .10, 'stamina': .10, 'aggression': .05, 'tightPossession': .05,
           'loftedPass': .05, 'speed': .08},
    'cm': {'lowPass': .14, 'ballControl': .13, 'dribbling': .10, 'tightPossession': .08, 'loftedPass': .10,
           'stamina': .10, 'speed': .10, 'acceleration': .07, 'defensiveProwess': .06,
           'attackingProwess': .06, 'finishing': .06},
    'am': {'attackingProwess': .14, 'ballControl': .14, 'dribbling': .14, 'lowPass': .10, 'finishing': .10,
           'speed': .10, 'acceleration': .08, 'tightPossession': .08, 'loftedPass': .04, 'balance': .04,
           'curl': .04},
    'cf': {'finishing': .22, 'attackingProwess': .16, 'ballControl': .10, 'headingAbility': .08,
           'speed': .10, 'acceleration': .08, 'physicalContact': .08, 'kickingPower': .06,
           'dribbling': .06, 'jump': .06},
}
_OVR_OFF = {'gk': -6.0, 'df': -5.0, 'dm': 2.0, 'cm': 0.0, 'am': 0.0, 'cf': 0.0}
_OVR_GROUP = {'GK': 'gk', 'CB': 'df', 'LB': 'df', 'RB': 'df', 'DMF': 'dm', 'CMF': 'cm', 'LMF': 'cm',
              'RMF': 'cm', 'AMF': 'am', 'LWF': 'am', 'RWF': 'am', 'SS': 'am', 'CF': 'cf'}


def est_overall(p):
    g = _OVR_GROUP[p.pos]
    return sum(p.stat(k) * w for k, w in _OVR_W[g].items()) + _OVR_OFF[g]


# ------------------------------------------------------------------ team fields
def stadium(t):
    return rstr(t.u, TEAM + 178, 120)


def set_stadium(t, s):
    if s != stadium(t):
        wstr(t.u, TEAM + 178, 120, s)
        wbits(t.u, TEAM + 27, 7, 1, 1)


def set_coach(t, s):
    if s != t.coach_name:
        wstr(t.u, COACH + 9, 46, s)
        wbits(t.u, COACH + 8, 0, 1, 1)


def placements(t):
    """Preset-1 formation slots: [(pos, x, y)]; x = depth (about 0-50), y = side (about 0-100, low = left)."""
    out = []
    for i in range(11):
        pi = t.u[TAC + 4 + i]
        out.append((POS[pi] if pi < len(POS) else 'CMF', t.u[TAC + 15 + 2 * i], t.u[TAC + 16 + 2 * i]))
    return out


TAKERS = [('Captain', 9), ('Penalties', 5), ('Long free kicks', 0), ('Short free kicks', 1),
          ('2nd free kick', 2), ('Left corners', 3), ('Right corners', 4)]


def takers(t):
    return list(t.u[TAC + 524:TAC + 534])


def set_taker(t, idx, slot):
    t.u[TAC + 524 + idx] = slot


# ------------------------------------------------------------------ faces (appearance block)
APP = 252          # playerAppearanceData inside the player record (240 + 12)
APP_LEN = 56
PHYS_FLAG = (244, 2)   # isPhysiqueChanged


def face_blob(p):
    return bytes(p.rec[APP:APP + APP_LEN])


def is_generic(blob):
    return not any(blob) or sum(1 for x in blob if x == 0x77) >= 20


def face_status(players):
    """['own' | 'shared' | 'generic'] per player. 'shared' = same face block as 2+ team-mates."""
    blobs = [face_blob(p) for p in players]
    cnt = {}
    for b in blobs:
        cnt[b] = cnt.get(b, 0) + 1
    out = []
    for b in blobs:
        out.append('generic' if is_generic(b) else 'shared' if cnt[b] >= 3 else 'own')
    return out


def donors_from(teds):
    """Distinct non-generic face blocks from loaded teams: [(name, blob)]."""
    seen, out = set(), []
    for t in teds:
        for p in t.players:
            b = face_blob(p)
            if not is_generic(b) and b not in seen:
                seen.add(b)
                out.append((p.name, b))
    return out


def give_faces(players, donors, only_missing=True, avoid=(), seed=None, targets=None):
    """Give players their own face from donor blocks. Exact name matches first, then unused donors.
    avoid: face blocks already used elsewhere (e.g. other teams of the season). Returns count changed."""
    rng = random.Random(seed)
    status = face_status(players)
    if targets is None:
        targets = [i for i, s in enumerate(status) if s != 'own' or not only_missing]
    if not targets or not donors:
        return 0
    key = lambda n: ' '.join(''.join(c for c in n.upper() if c.isalpha() or c == ' ').split())
    by_name = {}
    for n, b in donors:
        by_name.setdefault(key(n), b)
    used = set(avoid) | {face_blob(p) for i, p in enumerate(players) if i not in targets}
    pool = [b for _, b in donors if b not in used]
    rng.shuffle(pool)
    if not pool:
        pool = [b for _, b in donors]
        rng.shuffle(pool)
    k = 0
    for i in targets:
        p = players[i]
        b = by_name.get(key(p.name))
        if b is None or b in used:
            while k < len(pool) and pool[k] in used:
                k += 1
            b = pool[k % len(pool)]
            k += 1
        blob = bytearray(b)
        if bytes(blob) in used:                # donors ran out: vary the physique a little (never skin/face)
            for j in range(0, 7):
                lo, hi = blob[j] & 15, blob[j] >> 4
                lo = max(2, min(12, lo + rng.choice((-1, 0, 1))))
                hi = max(2, min(12, hi + rng.choice((-1, 0, 1))))
                blob[j] = lo | (hi << 4)
        p.rec[APP:APP + APP_LEN] = blob
        wbits(p.rec, PHYS_FLAG[0], PHYS_FLAG[1], 1, 1)
        used.add(bytes(blob))
        if isinstance(avoid, set):
            avoid.add(bytes(blob))
    return len(targets)
