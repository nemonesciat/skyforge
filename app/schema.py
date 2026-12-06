"""Record types in plain fields: what each field holds, for showing and editing in the Record panel, and where its
form IDs are, for copying a record into a plugin (fidmap).

Layouts after UESP's Skyrim Mod File Format pages and xEdit's record definitions (names and layouts only), checked
against every record of these types in Skyrim.esm, Update.esm, the DLC and Creation Club (each field and size seen).

A field's `fids` (for fidmap): None (no form IDs), a tuple of byte offsets, 'array' (every 4 bytes), 'lstring',
'vmad', 'mods' (alternate textures), 'ctda' (a condition).
A field's `show`: [(name, struct format, offset, label, kind)] where kind is int | float | fid | text | lstring |
enum:{...} | flags:{...}; or a list type ('list') for repeated fields (LVLO, CNTO, KWDA)."""
import struct

import condfuncs
import vmad

AT0 = (0,)

# ---------- where the form IDs are, by type (every field these types use) ----------
_COMMON = {
    'EDID': None, 'VMAD': 'vmad', 'OBND': None, 'FULL': 'lstring', 'DESC': 'lstring', 'MODL': None, 'MODT': None,
    'MODS': 'mods', 'MOD2': None, 'MO2T': None, 'MO2S': 'mods', 'MOD4': None, 'MO4T': None, 'MO4S': 'mods',
    'ICON': None, 'MICO': None, 'ICO2': None, 'MIC2': None, 'KSIZ': None, 'KWDA': 'array', 'YNAM': AT0, 'ZNAM': AT0,
    'EITM': AT0, 'EAMT': None, 'ETYP': AT0, 'BIDS': AT0, 'BAMT': AT0, 'DATA': None, 'COED': (0, 4),
}
FIDS = {
    'WEAP': dict(_COMMON, INAM=AT0, WNAM=AT0, TNAM=AT0, NAM9=AT0, NAM8=AT0, CNAM=AT0, SNAM=AT0, UNAM=AT0, XNAM=AT0,
                 DNAM=None, CRDT=(16,), VNAM=None, NNAM=None),
    'ARMO': dict(_COMMON, MODL=AT0, RNAM=AT0, TNAM=AT0, BOD2=None, BODT=None, DNAM=None),
    'AMMO': dict(_COMMON, DATA=(0,), ONAM='lstring'),
    'BOOK': dict(_COMMON, DATA=(4,), INAM=AT0, CNAM='lstring'),
    'KEYM': dict(_COMMON),
    'MISC': dict(_COMMON),
    'SLGM': dict(_COMMON, SOUL=None, SLCP=None, NAM0=AT0),
    'LVLI': dict(_COMMON, LVLD=None, LVLF=None, LLCT=None, LVLO=(4,), LVLG=AT0),
    'COBJ': dict(_COMMON, COCT=None, CNTO=AT0, CTDA='ctda', CIS1=None, CIS2=None, CNAM=AT0, BNAM=AT0, NAM1=None),
    'CONT': dict(_COMMON, COCT=None, CNTO=AT0, SNAM=AT0, QNAM=AT0),
    # characters: every field seen in the 7,281 NPC_ of the game's plugins
    'NPC_': dict(_COMMON, ACBS=None, SNAM=AT0, INAM=AT0, VTCK=AT0, TPLT=AT0, RNAM=AT0, DEST=None, DSTD=(8, 12),
                 DSTF=None, DMDL=None, DMDT=None, DMDS='mods', SPCT=None, SPLO=AT0, WNAM=AT0, ANAM=AT0, ATKR=AT0,
                 ATKD=(8, 28), ATKE=None, SPOR=AT0, OCOR=AT0, GWOR=AT0, ECOR=AT0, PRKZ=None, PRKR=AT0, COCT=None,
                 CNTO=AT0, AIDT=None, PKID=AT0, CNAM=AT0, SHRT='lstring', DNAM=None, PNAM=AT0, HCLF=AT0, ZNAM=AT0,
                 GNAM=AT0, NAM5=None, NAM6=None, NAM7=None, NAM8=None, CSDT=None, CSDI=AT0, CSDC=None, CSCR=AT0,
                 DOFT=AT0, SOFT=AT0, DPLT=AT0, CRIF=AT0, FTST=AT0, QNAM=None, NAM9=None, NAMA=None, TINI=None,
                 TINC=None, TINV=None, TIAS=None),
    # races: every field the load order's 240 RACE records use (measured value by value; INDX, MPAI, TINI, TINP, TIRS
    # are indexes, TINV values, BOD2 / VNAM / DATA flags and sizes: none are form IDs)
    'RACE': dict(_COMMON, SPCT=None, SPLO=AT0, WNAM=AT0, BOD2=None, DATA=None, MNAM=None, ANAM=None, FNAM=None,
                 MTNM=None, VTCK=(0, 4), DNAM=(0, 4), HCLF=(0, 4), TINL=None, PNAM=None, UNAM=None, ATKR=AT0,
                 ATKD=(8, 28), ATKE=None, NAM1=None, INDX=None, GNAM=AT0, NAM3=None, NAM4=AT0, NAM5=AT0, NAM7=AT0,
                 ONAM=AT0, LNAM=AT0, NAME=None, MTYP=AT0, SPED=None, VNAM=None, QNAM=AT0, UNES=AT0, PHTN=None,
                 PHWT=None, WKMV=AT0, RNMV=AT0, SWMV=AT0, FLMV=AT0, SNMV=AT0, SPMV=AT0, NAM0=None, HEAD=AT0, MPAI=None,
                 MPAV=None, RPRM=AT0, RPRF=AT0, AHCM=AT0, AHCF=AT0, FTSM=AT0, FTSF=AT0, DFTM=AT0, DFTF=AT0, TINI=None,
                 TINT=None, TINP=None, TIND=AT0, TINC=AT0, TINV=None, TIRS=None, NAM8=AT0, RNAM=AT0),
    # perks (588 in the load order): an effect's DATA holds a form when it's a quest stage (8 bytes) or an ability (4);
    # EPFD holds one after EPFT 4 or 5 (fidmap follows the EPFT before it); EPF2 is a button's text
    'PERK': dict(_COMMON, CTDA='ctda', CIS1=None, CIS2=None, DATA='perkdata', NNAM=AT0, PRKE='prke', PRKC=None,
                 EPFT='epft', EPF2='lstring', EPF3=None, EPFD='epfd', PRKF=None),
    # potions, ingredients, spells, enchantments, scrolls: each effect is EFID (the magic effect), EFIT, then its
    # own conditions
    'ALCH': dict(_COMMON, ENIT=(8, 16), EFID=AT0, EFIT=None, CTDA='ctda', CIS1=None, CIS2=None),
    'INGR': dict(_COMMON, ENIT=None, EFID=AT0, EFIT=None, CTDA='ctda', CIS1=None, CIS2=None),
    'SPEL': dict(_COMMON, SPIT=(32,), MDOB=AT0, EFID=AT0, EFIT=None, CTDA='ctda', CIS1=None, CIS2=None),
    'ENCH': dict(_COMMON, ENIT=(28, 32), EFID=AT0, EFIT=None, CTDA='ctda', CIS1=None, CIS2=None),
    'SCRL': dict(_COMMON, SPIT=(32,), MDOB=AT0, EFID=AT0, EFIT=None, CTDA='ctda', CIS1=None, CIS2=None),
    # leveled characters and spells, outfits, form lists, globals, keywords, classes
    'LVLN': dict(_COMMON, LVLD=None, LVLF=None, LLCT=None, LVLO=(4,), MODL=None, MODT=None),
    'LVSP': dict(_COMMON, LVLD=None, LVLF=None, LLCT=None, LVLO=(4,)),
    'OTFT': dict(_COMMON, INAM='array'),
    'FLST': dict(_COMMON, LNAM=AT0),
    'GLOB': dict(_COMMON, FNAM=None, FLTV=None),
    'KYWD': dict(_COMMON, CNAM=None),
    'CLAS': dict(_COMMON),
    # magic effects (form IDs in DATA where the game's 2,189 hold forms: checked offset by offset)
    'MGEF': dict(_COMMON, MDOB=AT0, DATA=(8, 24, 32, 36, 72, 76, 92, 96, 100, 108, 116, 120, 124, 128, 132, 136),
                 SNDD='pairs8at4', DNAM='lstring', CTDA='ctda', CIS1=None, CIS2=None, ESCE='array'),
    # things in the world
    'LIGH': dict(_COMMON, FNAM=None, SNAM=AT0),
    'STAT': dict(_COMMON, DNAM=(4,), MNAM=None),
    'DOOR': dict(_COMMON, SNAM=AT0, ANAM=AT0, BNAM=AT0, FNAM=None),
    'ACTI': dict(_COMMON, DEST=None, DSTD=(8, 12), DSTF=None, DMDL=None, DMDT=None, DMDS='mods', PNAM=None,
                 FNAM=None, KNAM=AT0, SNAM=AT0, VNAM=AT0, RNAM='lstring', WNAM=AT0),
    'FLOR': dict(_COMMON, PNAM=None, RNAM='lstring', FNAM=None, PFIG=AT0, SNAM=AT0, PFPC=None),
    'TREE': dict(_COMMON, PFIG=AT0, SNAM=AT0, PFPC=None, CNAM=None),
    'APPA': dict(_COMMON, QUAL=None),
    'FURN': dict(_COMMON, DEST=None, DSTD=(8, 12), DSTF=None, DMDL=None, DMDT=None, DMDS='mods', PNAM=None,
                 FNAM=None, KNAM=AT0, MNAM=None, WBDT=None, NAM1=AT0, ENAM=None, NAM0=None, FNMK=AT0, FNPR=None,
                 XMRK=None),
    # third batch (form IDs in arrays and wide fields: where the game's records hold forms, offset by offset)
    'FACT': dict(_COMMON, XNAM=AT0, JAIL=AT0, WAIT=AT0, STOL=AT0, PLCN=AT0, CRGR=AT0, JOUT=AT0, CRVA=None, RNAM=None,
                 MNAM='lstring', FNAM='lstring', VEND=AT0, VENC=AT0, VENV=None, PLVD=(4,), CITC=None, CTDA='ctda',
                 CIS1=None, CIS2=None),
    'SHOU': dict(_COMMON, MDOB=AT0, SNAM=(0, 4)),
    'WOOP': dict(_COMMON, TNAM='lstring'),
    'TXST': dict(_COMMON, TX00=None, TX01=None, TX02=None, TX03=None, TX04=None, TX05=None, TX06=None, TX07=None,
                 DODT=None, DNAM=None),
    'ARMA': dict(_COMMON, BODT=None, BOD2=None, RNAM=AT0, DNAM=None, MOD3=None, MO3T=None, MO3S='mods', MOD5=None,
                 MO5T=None, MO5S='mods', NAM0=AT0, NAM1=AT0, NAM2=AT0, NAM3=AT0, MODL=AT0, SNDD=AT0, ONAM=AT0),
    'MSTT': dict(_COMMON, DEST=None, DSTD=(8, 12), DSTF=None, DMDL=None, DMDT=None, DMDS='mods', SNAM=AT0),
    'MESG': dict(_COMMON, INAM=AT0, QNAM=AT0, DNAM=None, TNAM=None, ITXT='lstring', CTDA='ctda', CIS1=None, CIS2=None),
    'ECZN': dict(_COMMON, DATA=(0, 4)),
    'SOUN': dict(_COMMON, FNAM=None, SNDD=(16,), SDSC=AT0),
    'EQUP': dict(_COMMON, PNAM='array'),
    'HAZD': dict(_COMMON, MNAM=AT0, DATA=(24, 28, 32, 36)),
    'EXPL': dict(_COMMON, MNAM=AT0, DATA=(0, 4, 8, 12, 16, 20)),
    'PROJ': dict(_COMMON, DEST=None, DSTD=(8, 12), DSTF=None, DMDL=None, DMDT=None, DMDS='mods',
                 DATA=(16, 20, 36, 40, 56, 60, 64, 84, 88), NAM1=None, NAM2=None, VNAM=None),
    'LCTN': dict(_COMMON, LCPR=('every', 12, (0, 4)), ACPR=('every', 12, (0, 4)), RCPR=('every', 12, (0, 4)),
                 LCUN=('every', 12, (0, 4, 8)), ACUN=('every', 12, (0, 4, 8)),
                 LCSR=('every', 16, (0, 4, 8)), ACSR=('every', 16, (0, 4, 8)),
                 LCEC=AT0, ACEC=AT0, RCEC=AT0, LCID='array', ACID='array',
                 LCEP=('every', 12, (0, 4)), ACEP=('every', 12, (0, 4)),
                 PNAM=AT0, NAM1=AT0, FNAM=AT0, MNAM=AT0, RNAM=None, NAM0=AT0, CNAM=None),
    # quests: form IDs where the game's 2,640 hold forms, field by field (alias fills, packages, spells, factions,
    # voice types, display names); scripts with fragments (vmad.py)
    'QUST': dict(_COMMON, DNAM=None, ENAM=None, QTGL=AT0, FLTR=None, CTDA='ctda', CIS1=None, CIS2=None, NEXT=None,
                 ANAM=None, INDX=None, QSDT=None, SCHR=None, SCTX=None, SCDA=None, SCRO=AT0, QNAM=AT0, CNAM='lstring',
                 NAM0=AT0, QOBJ=None, FNAM=None, NNAM='lstring', QSTA=None, ALST=None, ALLS=None, ALID=None,
                 ALFI=None, ALFL=AT0, ALFR=AT0, ALUA=AT0, ALFA=None, ALRT=AT0, ALCO=AT0, ALCA=None, ALCL=None,
                 ALEQ=AT0, ALEA=None, ALFE=None, ALFD=None, ALNA=None, ALNT=None, ALDN=AT0, ALSP=AT0, ALFC=AT0,
                 ALPC=AT0, VTCK=AT0, SPOR=AT0, OCOR=AT0, GWOR=AT0, ECOR=AT0, KNAM=AT0, ALED=None, COCT=None,
                 CNTO=AT0),
    # dialogue: branches, topics, and their responses (in the topic's child group)
    'DLBR': dict(_COMMON, QNAM=AT0, TNAM=None, DNAM=None, SNAM=AT0),
    'DIAL': dict(_COMMON, PNAM=None, BNAM=AT0, QNAM=AT0, DATA=None, SNAM=None, TIFC=None),
    'INFO': dict(_COMMON, ENAM=None, TPIC=AT0, PNAM=AT0, CNAM=None, TCLT=AT0, DNAM=AT0, TRDT=(16,), NAM1='lstring',
                 NAM2=None, NAM3=None, SNAM=AT0, LNAM=AT0, CTDA='ctda', CIS1=None, CIS2=None, SCHR=None, SCDA=None,
                 SCTX=None, QNAM=AT0, SCRO=AT0, NEXT=None, RNAM='lstring', ANAM=AT0, TWAT=AT0, ONAM=AT0, DATA=None),
    # AI packages (a location's or target's form ID only for the kinds that hold one: checked over the game's 7,988)
    # (CNAM before PKCU is its combat style, after it a data value: fidmap follows the fields in order)
    'PACK': dict(_COMMON, PKDT='pkdt', PSDT=None, CTDA='ctda', CIS1=None, CIS2=None, CITC=None, PKCU='pkcu', ANAM=None,
                 TPIC=AT0, CNAM='pkcnam', PLDT='pldt', UNAM=None, XNAM=None, POBA=None, INAM=AT0, PDTO='pdto', POEA=None,
                 POCA=None, QNAM=AT0, PTDA='ptda', PRCB=None, PNAM=None, FNAM=None, PKC2=None, PFO2=None, PFOR=None,
                 BNAM=None, IDLF=None, IDLC=None, IDLT=None, IDLA='array', SCHR=None, SCTX=None, SCDA=None, TNAM=None,
                 SCRO=AT0),
    # scenes (forms where the game's 2,161 hold them: an action's topic, packages, old script data's quest)
    'SCEN': dict(_COMMON, FNAM=None, HNAM=None, NAM0=None, NEXT=None, WNAM=None, ALID=None, LNAM=None, DNAM=None,
                 ANAM=None, INAM=None, SNAM=None, ENAM=None, DATA=AT0, HTID=None, DMAX=None, DMIN=None, DEMO=None,
                 DEVA=None, PNAM=AT0, VNAM=None, CTDA='ctda', CIS1=None, CIS2=None, SCHR=None, QNAM=AT0, SCDA=None,
                 SCTX=None, SCRO=AT0),
    # the Story Manager: branch, quest and event nodes (every field the game's 696 have; a node's parent and the
    # sibling before it are nodes, a quest node's NNAM its quests)
    'SMBN': dict(_COMMON, PNAM=AT0, SNAM=AT0, CITC=None, CTDA='ctda', CIS1=None, CIS2=None, DNAM=None, XNAM=None),
    'SMQN': dict(_COMMON, PNAM=AT0, SNAM=AT0, CITC=None, CTDA='ctda', CIS1=None, CIS2=None, DNAM=None, XNAM=None,
                 MNAM=None, QNAM=None, NNAM=AT0, FNAM=None, RNAM=None),
    'SMEN': dict(_COMMON, PNAM=AT0, SNAM=AT0, CITC=None, CTDA='ctda', CIS1=None, CIS2=None, DNAM=None, XNAM=None,
                 ENAM=None),
}
# ---- world data and sound: weather, climate, image space, lighting template, region, water, music, acoustic space,
# idles (every field the load order's records use; form IDs measured value by value, then checked against xEdit's
# layouts: WTHR LNAM is the cloud layer count, SNAM's second half a sound type, RDAT / RDSA's flags and chances,
# CLMT / RDWT chances, LGTM DATA's rotations and DALC's colours only look like form IDs)
CLOUD_TAGS = tuple('%s0TX' % chr(48 + k) for k in range(32))      # (cloud layers 0-31: 00TX … 90TX, :0TX … O0TX)
FIDS.update({
    'WTHR': dict(_COMMON, **dict.fromkeys(CLOUD_TAGS), DNAM=None, CNAM=None, ANAM=None, BNAM=None, LNAM=None,
                 MNAM=AT0, NNAM=AT0, ONAM=None, RNAM=None, QNAM=None, PNAM=None, JNAM=None, NAM0=None, FNAM=None,
                 DATA=None, NAM1=None, SNAM=AT0, TNAM=AT0, IMSP=(0, 4, 8, 12), HNAM=(0, 4, 8, 12), DALC=None,
                 NAM2=None, NAM3=None, GNAM=AT0),
    'CLMT': dict(_COMMON, WLST=('every', 12, (0, 8)), FNAM=None, GNAM=None, TNAM=None),
    'IMGS': dict(_COMMON, ENAM=None, HNAM=None, CNAM=None, TNAM=None, DNAM=None),
    'LGTM': dict(_COMMON, DALC=None),
    # (a region is its area, then sections: RDAT (type, flags, priority) and that section's data)
    'REGN': dict(_COMMON, RCLR=None, WNAM=AT0, RPLI=None, RPLD=None, RDAT=None, RDOT=('every', 52, (0,)),
                 RDWT=('every', 12, (0, 8)), RDMP='lstring', RDGS=('every', 8, (0,)), RDMO=AT0,
                 RDSA=('every', 12, (0,)), RDID='array'),
    'WATR': dict(_COMMON, NNAM=None, ANAM=None, FNAM=None, MNAM=None, SNAM=AT0, TNAM=AT0, XNAM=AT0, INAM=AT0,
                 DNAM=None, GNAM=None, NAM0=None, NAM1=None, NAM2=None, NAM3=None, NAM4=None, NAM5=None),
    'MUSC': dict(_COMMON, FNAM=None, PNAM=None, WNAM=None, TNAM='array', CITC=None, CTDA='ctda', CIS1=None, CIS2=None),
    'ASPC': dict(_COMMON, SNAM=AT0, RDAT=AT0, BNAM=AT0),
    'IDLE': dict(_COMMON, CTDA='ctda', CIS1=None, CIS2=None, DNAM=None, ENAM=None, ANAM=(0, 4)),
})
# the order a type's fields go in (xEdit's), so a field a record didn't have goes where the game expects it
ORDER = {
    'NPC_': ('EDID VMAD OBND ACBS SNAM INAM VTCK TPLT RNAM DEST DSTD DSTF SPCT SPLO WNAM ANAM ATKR ATKD ATKE SPOR '
             'OCOR GWOR ECOR PRKZ PRKR COCT CNTO COED AIDT PKID KSIZ KWDA CNAM FULL SHRT DATA DNAM PNAM HCLF ZNAM '
             'GNAM NAM5 NAM6 NAM7 NAM8 CSDT CSDI CSDC CSCR DOFT SOFT DPLT CRIF FTST QNAM NAM9 NAMA TINI').split(),
    'PERK': 'EDID VMAD FULL DESC ICON CTDA CIS1 CIS2 DATA NNAM PRKE'.split(),
    # (a package's own fields, before its data (PKCU): as all 7,988 of the game's have them)
    'PACK': 'EDID VMAD PKDT PSDT CTDA CIS1 CIS2 IDLF IDLC IDLT IDLA CNAM QNAM PKCU'.split(),
    # (races: the fields before the body data (NAM1); the rest repeat in the body and head sections: the head data is
    # kind 'racehead', laid back whole)
    'RACE': ('EDID FULL DESC SPCT SPLO WNAM BOD2 KSIZ KWDA DATA MNAM ANAM MODT FNAM MTNM VTCK DNAM HCLF TINL PNAM UNAM '
             'ATKR ATKD ATKE NAM1').split(),
    # (the rest: as every record of the type in the game's plugins has them, worked out field by field)
    'MGEF': 'EDID VMAD FULL MDOB KSIZ KWDA DATA ESCE SNDD DNAM CTDA'.split(),
    'COBJ': 'EDID COCT CNTO COED CTDA CIS1 CIS2 CNAM BNAM NAM1'.split(),
    'DIAL': 'EDID FULL PNAM BNAM QNAM DATA SNAM TIFC'.split(),
    'DLBR': 'EDID QNAM TNAM DNAM SNAM'.split(),
    'QUST': ('EDID VMAD FULL DNAM ENAM QTGL FLTR CTDA NEXT ANAM').split(),
    'INFO': ('EDID VMAD DATA ENAM TPIC PNAM CNAM TCLT DNAM TRDT NAM1 NAM2 NAM3 SNAM LNAM CTDA CIS1 CIS2 SCHR SCDA '
             'SCTX QNAM SCRO NEXT RNAM ANAM TWAT ONAM').split(),
    'LIGH': 'EDID VMAD OBND MODL MODT DEST DSTD DMDL DMDT DSTF FULL ICON MICO DATA FNAM SNAM LNAM'.split(),
    'DOOR': 'EDID VMAD OBND FULL MODL MODT MODS DEST DSTD DMDL DMDT DSTF SNAM ANAM BNAM FNAM TNAM'.split(),
    'ACTI': 'EDID VMAD OBND FULL MODL MODT MODS DEST DSTD DMDL DMDT DMDS DSTF KSIZ KWDA PNAM SNAM VNAM RNAM WNAM FNAM KNAM'.split(),
    'FLOR': 'EDID VMAD OBND FULL MODL MODT MODS PNAM RNAM FNAM PFIG SNAM PFPC'.split(),
    'TREE': 'EDID OBND MODL MODT PFIG SNAM PFPC FULL CNAM'.split(),
    'APPA': 'EDID OBND FULL QUAL DESC DATA'.split(),
    'CLAS': 'EDID FULL DESC DATA'.split(),
    'FURN': ('EDID VMAD OBND FULL MODL MODT MODS DEST DSTD DMDL DMDT DMDS DSTF KSIZ KWDA PNAM FNAM KNAM MNAM WBDT NAM1 '
             'ENAM NAM0 FNMK FNPR XMRK').split(),
    'STAT': 'EDID OBND MODL MODT MODS DNAM MNAM'.split(),
    'FACT': ('EDID FULL XNAM DATA JAIL WAIT STOL PLCN CRGR JOUT CRVA RNAM MNAM FNAM VEND VENC VENV PLVD CITC CTDA CIS1 '
             'CIS2').split(),
    'SHOU': 'EDID FULL MDOB DESC SNAM'.split(),
    'WOOP': 'EDID FULL TNAM'.split(),
    'TXST': 'EDID OBND TX00 TX01 TX02 TX03 TX04 TX05 TX06 TX07 DODT DNAM'.split(),
    'ARMA': ('EDID BODT BOD2 RNAM DNAM MOD2 MO2T MO2S MOD3 MO3T MO3S MOD4 MO4T MO4S MOD5 MO5T MO5S NAM0 NAM1 NAM2 NAM3 '
             'MODL SNDD ONAM').split(),
    'MSTT': 'EDID OBND FULL MODL MODT MODS DEST DSTD DMDL DMDT DMDS DSTF DATA SNAM'.split(),
    'MESG': 'EDID DESC FULL INAM QNAM DNAM TNAM ITXT CTDA'.split(),
    'SOUN': 'EDID OBND FNAM SNDD SDSC'.split(),
    'EQUP': 'EDID PNAM DATA'.split(),
    'HAZD': 'EDID OBND FULL MODL MODT MNAM DATA'.split(),
    'EXPL': 'EDID OBND FULL MODL MODT EITM MNAM DATA'.split(),
    'PROJ': 'EDID OBND FULL MODL MODT DEST DSTD DSTF DATA NAM1 NAM2 VNAM'.split(),
    'LCTN': ('EDID LCPR LCUN LCSR LCEC LCID LCEP ACPR ACUN RCPR ACSR RCEC ACEC ACID ACEP FULL KSIZ KWDA PNAM NAM1 FNAM '
             'MNAM RNAM NAM0 CNAM').split(),
    'LVLN': 'EDID OBND LVLD LVLF LLCT LVLO MODL MODT'.split(),
    'LVSP': 'EDID OBND LVLD LVLF LLCT LVLO'.split(),
    # (Story Manager nodes, as all 696 of the game's have them: a quest node's quests last, QNAM their count, each
    # NNAM then its FNAM and RNAM when it has them)
    'SMBN': 'EDID PNAM SNAM CITC CTDA CIS1 CIS2 DNAM XNAM'.split(),
    'SMQN': 'EDID PNAM SNAM CITC CTDA CIS1 CIS2 DNAM XNAM MNAM QNAM NNAM FNAM RNAM'.split(),
    'SMEN': 'EDID PNAM SNAM CITC CTDA CIS1 CIS2 DNAM XNAM ENAM'.split(),
}
# (world data and sound: as the load order's records have them; a region's sections are placed by _regn_insert)
ORDER.update({
    'WTHR': ['EDID'] + list(CLOUD_TAGS) + ('DNAM CNAM ANAM BNAM LNAM MNAM NNAM RNAM QNAM ONAM PNAM JNAM NAM0 FNAM DATA '
                                           'NAM1 SNAM TNAM IMSP HNAM DALC MODL MODT NAM2 NAM3 GNAM').split(),
    'CLMT': 'EDID WLST FNAM GNAM MODL MODT TNAM'.split(),
    'IMGS': 'EDID ENAM HNAM CNAM TNAM DNAM'.split(),
    'LGTM': 'EDID DATA DALC'.split(),
    'REGN': 'EDID RCLR WNAM RPLI RPLD RDAT'.split(),
    'WATR': 'EDID NNAM FULL ANAM FNAM MNAM SNAM TNAM XNAM INAM DATA DNAM GNAM NAM0 NAM1 NAM2 NAM3 NAM4 NAM5'.split(),
    'MUSC': 'EDID FNAM PNAM WNAM TNAM CITC CTDA CIS1 CIS2'.split(),
    'ASPC': 'EDID OBND SNAM RDAT BNAM'.split(),
    'IDLE': 'EDID CTDA CIS1 CIS2 DNAM ENAM ANAM DATA'.split(),
})
# ---- sound: descriptors, music tracks, output models, categories (every field the load order's 3,407 SNDR, 358
# MUST, 86 SOPM and 18 SNCT use; form IDs: a descriptor's category, alternate and output model, a palette's tracks)
FIDS.update({
    'SNDR': dict(_COMMON, CNAM=None, GNAM=AT0, SNAM=AT0, ANAM=None, ONAM=AT0, FNAM=None, CTDA='ctda', CIS1=None,
                 CIS2=None, LNAM=None, BNAM=None),
    'MUST': dict(_COMMON, CNAM=None, FLTV=None, DNAM=None, ANAM=None, BNAM=None, FNAM=None, LNAM=None, CITC=None,
                 CTDA='ctda', CIS1=None, CIS2=None, SNAM='array'),
    'SOPM': dict(_COMMON, NAM1=None, FNAM=None, MNAM=None, CNAM=None, SNAM=None, ONAM=None, ANAM=None),
    'SNCT': dict(_COMMON, FNAM=None, PNAM=AT0, VNAM=None, UNAM=None),
})
ORDER.update({
    'SNDR': 'EDID CNAM GNAM SNAM ANAM ONAM FNAM CTDA CIS1 CIS2 LNAM BNAM'.split(),
    'MUST': 'EDID CNAM FLTV DNAM ANAM BNAM FNAM LNAM CITC CTDA CIS1 CIS2 SNAM'.split(),
    'SOPM': 'EDID FNAM NAM1 MNAM CNAM SNAM ONAM ANAM'.split(),
    'SNCT': 'EDID FULL FNAM PNAM VNAM UNAM'.split(),
})
# (a member field a record may lack, made from zeros when one of its values is set: {(type, tag): size})
MAKE_EMPTY = {('FACT', 'VENV'): 12, ('FACT', 'PLVD'): 12, ('DLVW', 'ENAM'): 4, ('DLVW', 'DNAM'): 1, ('SNDR', 'LNAM'): 4, ('MUST', 'FLTV'): 4, ('MUST', 'DNAM'): 4, ('MUST', 'LNAM'): 12}
# ---- the second batch: loading screens, combat styles, voice types, colours, landscape textures, grass, art objects,
# effect shaders, image space modifiers, location ref types, eyes, talking activators, idle markers and the smaller
# kinds (every field the load order's records use). Form IDs measured value by value: only values of 0x800 and up that
# name a form counted, since counts and flags (1, 2, 5…) name the game's engine forms below 0x800 (CSTY / CLFM / LTEX
# flags, IMAD's key counts, EFSH's blend modes, SPGD's subtexture counts); then checked against xEdit's layouts.
# EFSH DATA: debris at 244, ambient sound at 308; BPTD BPND: debris / explosions (12 16 32 36, zero in the game's)
# and impact data sets (68 72); DUAL DATA: five forms then flags.
IMAD_MULT = tuple(chr(k) + 'IAD' for k in range(21))          # (an image space value's ×: 00IAD … 14IAD)
IMAD_ADD = tuple(chr(0x40 + k) + 'IAD' for k in range(21))    # (…and its +: @IAD … TIAD)
IMAD_KEYS = ('BNAM VNAM TNAM NAM3 RNAM SNAM UNAM NAM1 NAM2 WNAM XNAM YNAM NAM4'.split() +
             [t for k in range(21) for t in (IMAD_MULT[k], IMAD_ADD[k])])
VOLI_TAGS = 'CNAM DNAM ENAM FNAM GNAM HNAM INAM JNAM KNAM LNAM MNAM NNAM'.split()
FIDS.update({
    'LSCR': dict(_COMMON, CTDA='ctda', CIS1=None, CIS2=None, NNAM=AT0, SNAM=None, RNAM=None, ONAM=None, XNAM=None),
    'CSTY': dict(_COMMON, CSGD=None, CSMD=None, CSME=None, CSCR=None, CSLR=None, CSFL=None),
    'VTYP': dict(_COMMON, DNAM=None),
    'CLFM': dict(_COMMON, CNAM=None, FNAM=None),
    'LTEX': dict(_COMMON, TNAM=AT0, MNAM=AT0, HNAM=None, SNAM=None, GNAM=AT0, INAM=None),
    'GRAS': dict(_COMMON),
    'ARTO': dict(_COMMON, DNAM=None),
    'EFSH': dict(_COMMON, NAM7=None, NAM8=None, NAM9=None, DATA=(244, 308)),
    'IMAD': dict(_COMMON, DNAM=None, **dict.fromkeys(IMAD_KEYS)),
    'LCRT': dict(_COMMON, CNAM=None),
    'EYES': dict(_COMMON),
    'TACT': dict(_COMMON, DEST=None, DSTD=(8, 12), DSTF=None, DMDL=None, DMDT=None, DMDS='mods', PNAM=None, FNAM=None,
                 SNAM=AT0, VNAM=AT0),
    'IDLM': dict(_COMMON, IDLF=None, IDLC=None, IDLT=None, IDLA='array'),
    'DEBR': dict(_COMMON),
    'DUAL': dict(_COMMON, DATA=(0, 4, 8, 12, 16)),
    'MOVT': dict(_COMMON, MNAM=None, SPED=None, INAM=None),
    'ADDN': dict(_COMMON, DNAM=None, SNAM=AT0),
    'ANIO': dict(_COMMON, BNAM=None),
    'MATO': dict(_COMMON, DNAM=None),
    'VOLI': dict(_COMMON, **dict.fromkeys(VOLI_TAGS)),
    'ASTP': dict(_COMMON, MPRT=None, FPRT=None, MCHT=None, FCHT=None),
    'SPGD': dict(_COMMON),
    'COLL': dict(_COMMON, BNAM=None, FNAM=None, GNAM=None, MNAM=None, INTV=None, CNAM='array'),
    'BPTD': dict(_COMMON, BPTN='lstring', BPNN=None, BPNT=None, BPNI=None, BPND=(12, 16, 32, 36, 68, 72), NAM1=None,
                 NAM4=None, NAM5=None),
    'FSTP': dict(_COMMON, DATA=AT0, ANAM=None),
    'FSTS': dict(_COMMON, XCNT=None, DATA='array'),
    'IPCT': dict(_COMMON, DODT=None, DNAM=AT0, ENAM=AT0, SNAM=AT0, NAM1=AT0, NAM2=AT0),
    'IPDS': dict(_COMMON, PNAM=(0, 4)),
    'CAMS': dict(_COMMON, MNAM=AT0),
    'CPTH': dict(_COMMON, CTDA='ctda', CIS1=None, CIS2=None, ANAM=(0, 4), SNAM=AT0),
    'RFCT': dict(_COMMON, DATA=(0, 4)),
    'MATT': dict(_COMMON, PNAM=AT0, MNAM=None, CNAM=None, BNAM=None, FNAM=None, HNAM=AT0),
    'AACT': dict(_COMMON, CNAM=None),
    'REVB': dict(_COMMON),
    'DOBJ': dict(_COMMON, DNAM='pairs8at4'),         # (pairs: a four-letter use, then the form)
})
ORDER.update({
    'LSCR': 'EDID DESC CTDA CIS1 CIS2 NNAM SNAM RNAM ONAM XNAM MOD2'.split(),
    'CSTY': 'EDID CSGD CSMD CSME CSCR CSLR CSFL DATA'.split(),
    'VTYP': 'EDID DNAM'.split(),
    'CLFM': 'EDID FULL CNAM FNAM'.split(),
    'LTEX': 'EDID TNAM MNAM HNAM SNAM GNAM INAM'.split(),
    'GRAS': 'EDID OBND MODL MODT DATA'.split(),
    'ARTO': 'EDID OBND MODL MODT DNAM'.split(),
    'EFSH': 'EDID ICON ICO2 NAM7 NAM8 NAM9 DATA'.split(),
    'IMAD': ['EDID', 'DNAM'] + IMAD_KEYS,
    'LCRT': 'EDID CNAM'.split(),
    'EYES': 'EDID FULL ICON DATA'.split(),
    'TACT': 'EDID VMAD OBND FULL MODL MODT MODS DEST DSTD DMDL DMDT DMDS DSTF KSIZ KWDA PNAM SNAM FNAM VNAM'.split(),
    'IDLM': 'EDID OBND IDLF IDLC IDLT IDLA'.split(),
    'DUAL': 'EDID OBND DATA'.split(),
    'MOVT': 'EDID MNAM SPED INAM'.split(),
    'ADDN': 'EDID OBND MODL MODT DATA SNAM DNAM'.split(),
    'ANIO': 'EDID MODL MODT BNAM'.split(),
    'MATO': 'EDID MODL MODT DNAM DATA'.split(),
    'VOLI': ['EDID'] + VOLI_TAGS,
    'ASTP': 'EDID MPRT FPRT MCHT FCHT DATA'.split(),
    'SPGD': 'EDID DATA ICON'.split(),
    'COLL': 'EDID DESC BNAM FNAM GNAM MNAM INTV CNAM'.split(),
    'FSTP': 'EDID DATA ANAM'.split(),
    'IPCT': 'EDID MODL MODT DATA DODT DNAM ENAM SNAM NAM1 NAM2'.split(),
    'IPDS': 'EDID PNAM'.split(),
    'CAMS': 'EDID MODL MODT DATA MNAM'.split(),
    'CPTH': 'EDID CTDA CIS1 CIS2 ANAM DATA SNAM'.split(),
    'RFCT': 'EDID DATA'.split(),
    'MATT': 'EDID PNAM MNAM CNAM BNAM FNAM HNAM'.split(),
    'AACT': 'EDID CNAM'.split(),
    'REVB': 'EDID DATA'.split(),
})
TYPES = tuple(FIDS)

# ---------- the plain fields ----------
BODY = {0x1: 'Head', 0x2: 'Hair', 0x4: 'Body', 0x8: 'Hands', 0x10: 'Forearms', 0x20: 'Amulet', 0x40: 'Ring',
        0x80: 'Feet', 0x100: 'Calves', 0x200: 'Shield', 0x400: 'Tail', 0x800: 'Long hair', 0x1000: 'Circlet',
        0x2000: 'Ears'}
WEAPON_ANIMS = {0: 'Hand to hand', 1: 'One-handed sword', 2: 'One-handed dagger', 3: 'One-handed axe', 4: 'One-handed mace',
                5: 'Two-handed sword', 6: 'Two-handed axe', 7: 'Bow', 8: 'Staff', 9: 'Crossbow'}
ATTACK_ANIMS = {255: 'Default', 26: 'Attack left', 32: 'Attack right', 38: 'Attack 3', 44: 'Attack 4', 50: 'Attack 5', 56: 'Attack 6',
                62: 'Attack 7', 68: 'Attack 8', 74: 'Attack loop', 80: 'Attack spin', 86: 'Attack spin 2', 97: 'Place mine',
                103: 'Place mine 2', 109: 'Attack throw', 115: 'Attack throw 2', 121: 'Attack throw 3', 127: 'Attack throw 4',
                133: 'Attack throw 5'}
SOUND_LEVELS = {0: 'Loud', 1: 'Normal', 2: 'Silent', 3: 'Very loud'}
SKILLS = {-1: 'None', 6: 'One-handed', 7: 'Two-handed', 8: 'Archery', 9: 'Block', 10: 'Smithing', 11: 'Heavy armor',
          12: 'Light armor', 13: 'Pickpocket', 14: 'Lockpicking', 15: 'Sneak', 16: 'Alchemy', 17: 'Speech',
          18: 'Alteration', 19: 'Conjuration', 20: 'Destruction', 21: 'Illusion', 22: 'Restoration', 23: 'Enchanting'}
NAME = ('FULL', 'Name', 'lstring')
VALUE_WEIGHT = [('value', '<I', 0, 'Value', 'int'), ('weight', '<f', 4, 'Weight', 'float')]
SHOW = {
    'WEAP': [NAME, ('DATA', [('value', '<I', 0, 'Value', 'int'), ('weight', '<f', 4, 'Weight', 'float'),
                             ('damage', '<H', 8, 'Damage', 'int')]),
             # (DNAM, 100 bytes in all of the game's 3,267: xEdit's layout, the CK's Weapon window; offsets worked out from it)
             ('DNAM', [('anim', '<B', 0, 'Animation type', 'enum', WEAPON_ANIMS), ('speed', '<f', 4, 'Speed', 'float'),
                       ('reach', '<f', 8, 'Reach', 'float'),
                       ('flags', '<H', 12, 'Flags', 'flags', {0x1: 'Ignores normal weapon resistance', 0x8: "Can't drop",
                                                              0x20: 'Embedded weapon', 0x80: 'Not playable'}),
                       ('fov', '<f', 16, 'Sight FOV', 'float'), ('vats', '<B', 24, 'VATS to-hit chance (unused in Skyrim)', 'int'),
                       ('attack', '<B', 25, 'Attack animation', 'enum', ATTACK_ANIMS), ('projectiles', '<B', 26, 'Projectiles', 'int'),
                       ('rangemin', '<f', 28, 'Range min', 'float'), ('rangemax', '<f', 32, 'Range max', 'float'),
                       ('onhit', '<I', 36, 'On hit', 'enum', {0: 'No formula behaviour', 1: 'Dismember only', 2: 'Explode only', 3: 'No dismember or explode'}),
                       ('flags2', '<I', 40, 'More flags', 'flags', {0x1: 'Player only', 0x2: 'NPCs use ammo', 0x10: 'Minor crime',
                                                                     0x20: 'Range fixed', 0x40: 'Not used in normal combat',
                                                                     0x1000: 'Non-hostile', 0x2000: 'Bound weapon'}),
                       ('animmult', '<f', 44, 'Attack animation ×', 'float'), ('rumble_l', '<f', 52, 'Rumble left', 'float'),
                       ('rumble_r', '<f', 56, 'Rumble right', 'float'), ('rumble_t', '<f', 60, 'Rumble seconds', 'float'),
                       ('skill', '<i', 76, 'Skill', 'enum', SKILLS), ('resist', '<i', 88, 'Resist (actor value)', 'int'),
                       ('stagger', '<f', 96, 'Stagger', 'float')]),
             ('CRDT', [('crit', '<H', 0, 'Critical damage', 'int'), ('critmult', '<f', 4, 'Critical chance ×', 'float'),
                       ('critdeath', '<B', 8, 'Critical effect on death only', 'enum', {0: 'No', 1: 'Yes'}),
                       ('critspell', '<I', 16, 'Critical effect', 'fid')]),
             ('EITM', 'Enchantment', 'fid'), ('KWDA', 'Keywords', 'fids'), ('DESC', 'Description', 'lstring')],
    'ARMO': [NAME, ('DATA', [('value', '<i', 0, 'Value', 'int'), ('weight', '<f', 4, 'Weight', 'float')]),
             ('DNAM', [('rating', '<i', 0, 'Armor rating ×100', 'int')]),
             ('BOD2', [('slots', '<I', 0, 'Body slots', 'flags', BODY),
                       ('kind', '<I', 4, 'Type', 'enum', {0: 'Light armor', 1: 'Heavy armor', 2: 'Clothing'})]),
             ('EITM', 'Enchantment', 'fid'), ('MODL', 'Looks (ARMA)', 'fid'), ('KWDA', 'Keywords', 'fids'),
             ('DESC', 'Description', 'lstring')],
    'AMMO': [NAME, ('DATA', [('projectile', '<I', 0, 'Projectile', 'fid'), ('damage', '<f', 8, 'Damage', 'float'),
                             ('value', '<I', 12, 'Value', 'int'), ('weight', '<f', 16, 'Weight', 'float')]),
             ('KWDA', 'Keywords', 'fids'), ('DESC', 'Description', 'lstring')],
    'BOOK': [NAME, ('DATA', [('value', '<I', 8, 'Value', 'int'), ('weight', '<f', 12, 'Weight', 'float'),
                             ('skill', '<i', 4, 'Teaches (skill)', 'enum', SKILLS)]),
             ('DESC', 'Book text', 'lstring'), ('KWDA', 'Keywords', 'fids')],
    'KEYM': [NAME, ('DATA', VALUE_WEIGHT), ('KWDA', 'Keywords', 'fids')],
    'MISC': [NAME, ('DATA', VALUE_WEIGHT), ('KWDA', 'Keywords', 'fids')],
    'SLGM': [NAME, ('DATA', VALUE_WEIGHT),
             ('SOUL', [('soul', '<B', 0, 'Soul inside', 'enum', {0: 'Empty', 1: 'Petty', 2: 'Lesser', 3: 'Common', 4: 'Greater', 5: 'Grand'})]),
             ('SLCP', [('cap', '<B', 0, 'Holds up to', 'enum', {1: 'Petty', 2: 'Lesser', 3: 'Common', 4: 'Greater', 5: 'Grand'})])],
    'LVLI': [('LVLD', [('none', '<B', 0, 'Chance of nothing (%)', 'int')]),
             ('LVLF', [('flags', '<B', 0, 'How it picks', 'flags', {1: 'From all levels up to the player\'s', 2: 'Each of the count', 4: 'Use all'})]),
             ('LVLO', 'Entries', 'list', [('level', '<H', 0, 'Level', 'int'), ('item', '<I', 4, 'Item', 'fid'), ('count', '<H', 8, 'Count', 'int')])],
    'COBJ': [('CNAM', 'Makes', 'fid'), ('NAM1', [('count', '<H', 0, 'How many', 'int')]), ('BNAM', 'At (workbench keyword)', 'fid'),
             ('CNTO', 'Needs', 'list', [('item', '<I', 0, 'Item', 'fid'), ('count', '<i', 4, 'Count', 'int')]),
             ('CTDA', 'Only when', 'conds')],
    'CONT': [NAME, ('CNTO', 'Contents', 'list', [('item', '<I', 0, 'Item', 'fid'), ('count', '<i', 4, 'Count', 'int')]),
             ('DATA', [('flags', '<B', 0, 'Flags', 'flags', {2: 'Respawns'})])],
}
NPC_FLAGS = {0x1: 'Female', 0x2: 'Essential', 0x8: 'Respawns', 0x10: 'Works out its stats', 0x20: 'Unique',
             0x40: 'Doesn\'t affect stealth', 0x80: 'Level scales with the player', 0x800: 'Protected',
             0x4000: 'Summonable', 0x10000: 'Doesn\'t bleed', 0x100000: 'Simple actor', 0x20000000: 'Ghost',
             0x80000000: 'Invulnerable'}
TEMPLATE_USE = {0x1: 'Traits', 0x2: 'Stats', 0x4: 'Factions', 0x8: 'Spells', 0x10: 'AI data', 0x20: 'AI packages',
                0x80: 'Base data', 0x100: 'Inventory', 0x200: 'Scripts', 0x400: 'Package list', 0x800: 'Attack data',
                0x1000: 'Keywords'}
SKILL_ORDER = ('One-handed', 'Two-handed', 'Archery', 'Block', 'Smithing', 'Heavy armor', 'Light armor', 'Pickpocket',
               'Lockpicking', 'Sneak', 'Alchemy', 'Speech', 'Alteration', 'Conjuration', 'Destruction', 'Illusion',
               'Restoration', 'Enchanting')
SHOW['NPC_'] = [
    NAME, ('SHRT', 'Short name', 'lstring'),
    ('ACBS', [('flags', '<I', 0, 'Flags', 'flags', NPC_FLAGS), ('level', '<H', 8, 'Level (÷1000 if it scales)', 'int'),
              ('minlevel', '<H', 10, 'Lowest level', 'int'), ('maxlevel', '<H', 12, 'Highest level', 'int'),
              ('speed', '<H', 14, 'Speed (%)', 'int'), ('health', '<h', 20, 'Health +', 'int'),
              ('magicka', '<h', 4, 'Magicka +', 'int'), ('stamina', '<h', 6, 'Stamina +', 'int'),
              ('uses', '<H', 18, 'From its template', 'flags', TEMPLATE_USE)]),
    ('TPLT', 'Template', 'fid'), ('RNAM', 'Race', 'fid'), ('CNAM', 'Class', 'fid'), ('VTCK', 'Voice', 'fid'),
    ('DOFT', 'Outfit', 'fid'), ('SOFT', 'Sleeping outfit', 'fid'), ('WNAM', 'Skin', 'fid'), ('ZNAM', 'Combat style', 'fid'),
    ('CRIF', 'Crime faction', 'fid'), ('INAM', 'Death item', 'fid'), ('HCLF', 'Hair colour', 'fid'),
    ('PNAM', 'Head parts', 'fids'),
    ('NAM6', [('height', '<f', 0, 'Height', 'float')]), ('NAM7', [('weight', '<f', 0, 'Weight (0-100)', 'float')]),
    ('FTST', 'Complexion', 'fid'), ('NAM9', 'Face', 'face'),
    ('AIDT', [('aggression', '<B', 0, 'Aggression', 'enum', {0: 'Unaggressive', 1: 'Aggressive', 2: 'Very aggressive', 3: 'Frenzied'}),
              ('confidence', '<B', 1, 'Confidence', 'enum', {0: 'Cowardly', 1: 'Cautious', 2: 'Average', 3: 'Brave', 4: 'Foolhardy'}),
              ('morality', '<B', 3, 'Morality', 'enum', {0: 'Any crime', 1: 'Violence against enemies', 2: 'Property crime only', 3: 'No crime'}),
              ('mood', '<B', 4, 'Mood', 'enum', {0: 'Neutral', 1: 'Angry', 2: 'Fear', 3: 'Happy', 4: 'Sad', 5: 'Surprised', 6: 'Puzzled', 7: 'Disgusted'}),
              ('assistance', '<B', 5, 'Helps', 'enum', {0: 'Nobody', 1: 'Allies', 2: 'Friends and allies'})]),
    ('DNAM', [('hp', '<H', 36, 'Health', 'int'), ('mp', '<H', 38, 'Magicka', 'int'), ('sp', '<H', 40, 'Stamina', 'int')] +
             [('skill%d' % n, '<B', n, s, 'int') for n, s in enumerate(SKILL_ORDER)]),
    ('SNAM', 'Factions', 'list', [('faction', '<I', 0, 'Faction', 'fid'), ('rank', '<b', 4, 'Rank', 'int')]),
    ('CNTO', 'Inventory', 'list', [('item', '<I', 0, 'Item', 'fid'), ('count', '<i', 4, 'Count', 'int')]),
    ('PRKR', 'Perks', 'list', [('perk', '<I', 0, 'Perk', 'fid'), ('rank', '<B', 4, 'Rank', 'int')]),
    ('SPLO', 'Spells', 'fids'), ('PKID', 'AI packages', 'fids'), ('KWDA', 'Keywords', 'fids'),
]
RACE_FLAGS = {0x1: 'Playable', 0x2: 'FaceGen head', 0x4: 'Child', 0x8: 'Tilts front and back', 0x10: 'Tilts left and right',
              0x20: 'No shadow', 0x40: 'Swims', 0x80: 'Flies', 0x100: 'Walks', 0x200: 'Immobile', 0x400: 'Can\'t be pushed',
              0x800: 'No combat in water', 0x1000: 'Doesn\'t turn to look', 0x2000: 'No blood spray', 0x4000: 'No blood decals',
              0x8000: 'Head-tracking animations', 0x10000: 'Spells from the magic node', 0x20000: 'Feet follow the ground',
              0x40000: 'Ragdoll collision', 0x80000: 'Heals in combat', 0x100000: 'Can\'t open doors',
              0x200000: 'The player can talk to them', 0x400000: 'No knockdowns', 0x800000: 'Can be pickpocketed',
              0x1000000: 'Always uses a proxy controller', 0x2000000: 'No blood on weapons', 0x4000000: 'Adds to the head parts list',
              0x8000000: 'Replaces the head parts list', 0x10000000: 'Can pick things up', 0x20000000: 'Several membrane shaders',
              0x40000000: 'Can dual wield', 0x80000000: 'Keeps off roads'}
RACE_SIZE = {0: 'Small', 1: 'Medium', 2: 'Large', 3: 'Extra large'}
# DATA (164 bytes, the same layout in all 240 races): seven skill boosts (skill, amount), heights and weights,
# flags, starting health / magicka / stamina, carry weight, regeneration, unarmed damage and reach
SHOW['RACE'] = [
    NAME, ('DESC', 'Description', 'lstring'),
    ('DATA', [('flags', '<I', 32, 'Flags', 'flags', RACE_FLAGS)] +
     [m for k in range(7) for m in (('skill%d' % k, '<b', 2 * k, 'Skill bonus %d' % (k + 1), 'enum', SKILLS),
                                    ('boost%d' % k, '<B', 2 * k + 1, 'Bonus %d' % (k + 1), 'int'))] +
     [('mheight', '<f', 16, 'Height (male)', 'float'), ('fheight', '<f', 20, 'Height (female)', 'float'),
      ('mweight', '<f', 24, 'Weight (male)', 'float'), ('fweight', '<f', 28, 'Weight (female)', 'float'),
      ('health', '<f', 36, 'Starting health', 'float'), ('magicka', '<f', 40, 'Starting magicka', 'float'),
      ('stamina', '<f', 44, 'Starting stamina', 'float'), ('carry', '<f', 48, 'Carry weight', 'float'),
      ('hregen', '<f', 84, 'Health regeneration (%/s)', 'float'), ('mregen', '<f', 88, 'Magicka regeneration (%/s)', 'float'),
      ('sregen', '<f', 92, 'Stamina regeneration (%/s)', 'float'), ('unarmed', '<f', 96, 'Unarmed damage', 'float'),
      ('reach', '<f', 100, 'Unarmed reach', 'float'), ('size', '<I', 64, 'Size', 'enum', RACE_SIZE),
      ('mass', '<f', 52, 'Mass', 'float')]),
    ('SPLO', 'Abilities and spells', 'fids'), ('WNAM', 'Skin', 'fid'), ('KWDA', 'Keywords', 'fids'),
    ('VTCK', [('male', '<I', 0, 'Voice (male)', 'fid'), ('female', '<I', 4, 'Voice (female)', 'fid')]),
    ('HCLF', [('male', '<I', 0, 'Hair colour (male)', 'fid'), ('female', '<I', 4, 'Hair colour (female)', 'fid')]),
    ('NAM0', 'Head', 'racehead'),
]

YES_NO = {0: 'No', 1: 'Yes'}
PERK_FUNCTIONS = {1: 'Set to', 2: 'Add', 3: 'Multiply by', 4: 'Add a range', 5: 'Add actor value \u00d7', 6: 'Absolute value',
                  7: 'Negative absolute value', 8: 'Add a leveled list', 9: 'Add an activate choice', 10: 'Pick a spell',
                  11: 'Pick a text', 12: 'Set to actor value \u00d7', 13: 'Multiply by actor value \u00d7',
                  14: 'Multiply by 1 + actor value \u00d7', 15: 'Set a text'}
SHOW['PERK'] = [
    NAME, ('DESC', 'Description', 'lstring'),
    ('DATA', [('trait', '<B', 0, 'Trait', 'enum', YES_NO), ('level', '<B', 1, 'Level', 'int'), ('ranks', '<B', 2, 'Ranks', 'int'),
              ('playable', '<B', 3, 'Playable', 'enum', YES_NO), ('hidden', '<B', 4, 'Hidden', 'enum', YES_NO)]),
    ('NNAM', 'Next perk', 'fid'), ('CTDA', 'Only when', 'conds'), ('PRKE', 'Effects', 'perkfx'),
]


# ---------- destructible object data (DEST, then stages DSTD [DMDL DMDT DMDS] DSTF): the CK's Destructible window ----------
# xEdit's wbDEST (dev-4.1.6): DEST health i32, stage count u8, VATS targetable u8, 2 unknown; DSTD health % u8, index u8,
# model damage stage u8, flags u8 (1 cap damage, 2 disable, 4 destroy, 8 ignore external damage), self damage a second
# i32, explosion, debris, debris count i32 (20 bytes); DMDL a damaged model with its data; DSTF ends a stage.
DEST_TAGS = ('DEST', 'DSTD', 'DMDL', 'DMDT', 'DMDS', 'DSTF')
DEST_FLAGS = {1: 'Cap damage', 2: 'Disable', 4: 'Destroy', 8: 'Ignore external damage'}


def _dest_block(fields):
    """(start, end, DEST bytes or None, [stage fields]) of a record's destruction block."""
    start = next((n for n, (t, _b) in enumerate(fields) if t == 'DEST'), None)
    if start is None:
        return None, None, None, []
    end, stages, cur = start + 1, [], None
    while end < len(fields) and fields[end][0] in DEST_TAGS[1:]:
        t = fields[end][0]
        if t == 'DSTD':
            cur = [fields[end]]
            stages.append(cur)
        elif cur is not None:
            cur.append(fields[end])
        end += 1
    return start, end, fields[start][1], stages


def _dest_decode(fields, key_of, name_of=None):
    start, _end, head, stages = _dest_block(fields)
    if start is None:
        return None
    hp, _cnt, vats = struct.unpack_from('<iBB', head, 0) if len(head) >= 6 else (0, 0, 0)
    rows = []
    for n, st in enumerate(stages):
        d = st[0][1]
        if len(d) < 20:
            continue
        pct, idx, mstage, fl, selfd, expl, debr, dcount = struct.unpack_from('<BBBBiIIi', d, 0)
        model = next((b.split(bytes(1))[0].decode('cp1252', 'replace') for t, b in st if t == 'DMDL'), '')
        rows.append({'health': pct, 'index': idx, 'stage': mstage, 'flags': fl, 'selfdamage': selfd,
                     'explosion': _named(expl, key_of, name_of), 'debris': _named(debr, key_of, name_of), 'debriscount': dcount,
                     'model': model, '_n': n})
    return {'health': hp, 'vats': bool(vats), 'stages': rows}


def _named(v, key_of, name_of):
    """A form ID as the page shows a link: [key, name] (just the key when no names are to hand), '' for none."""
    if not v:
        return ''
    return [key_of(v), name_of(v)] if name_of else key_of(v)


def _dest_encode(value, fields, fid_of):
    """The destruction block for value (None: none), bytes no value covers kept from the stage each row came from."""
    _s, _e, head, old = _dest_block(fields)
    if not value:
        return []
    h = bytearray(head or bytes(8))
    rows = value.get('stages') or []
    struct.pack_into('<iBB', h, 0, int(value.get('health') or 0), len(rows), 1 if value.get('vats') else 0)
    out = [('DEST', bytes(h))]
    for row in rows:
        was = old[row['_n']] if isinstance(row.get('_n'), int) and 0 <= row['_n'] < len(old) else None
        d = bytearray(was[0][1] if was else bytes(20))
        k = lambda v: fid_of(v[0] if isinstance(v, list) else v) if v else 0
        struct.pack_into('<BBBBiIIi', d, 0, int(row.get('health') or 0) & 0xFF, int(row.get('index') or 0) & 0xFF,
                         int(row.get('stage') or 0) & 0xFF, int(row.get('flags') or 0) & 0xFF, int(row.get('selfdamage') or 0),
                         k(row.get('explosion')), k(row.get('debris')), int(row.get('debriscount') or 0))
        out.append(('DSTD', bytes(d)))
        model = (row.get('model') or '').strip()
        old_model = next((b.split(bytes(1))[0].decode('cp1252', 'replace') for t, b in was if t == 'DMDL'), '') if was else ''
        if model and was and model == old_model:
            out += [f for f in was[1:] if f[0] in ('DMDL', 'DMDT', 'DMDS')]
        elif model:
            out.append(('DMDL', model.encode('cp1252', 'replace') + b'\0'))
        out.append(('DSTF', b''))
    return out


FURN_TAGS = ('ENAM', 'NAM0', 'FNMK', 'FNPR')
FURN_TYPES = {1: 'Sit', 2: 'Lie down', 4: 'Lean'}
FURN_POINTS = {1: 'Front', 2: 'Behind', 4: 'Right', 8: 'Left', 16: 'Up'}


def _furn_block(fields):
    """(start, end, [[ENAM group fields]], [FNPR bytes]) of a furniture's marker block (xEdit's wbFURN: each marker's
    disabled entry points and keyword as ENAM [NAM0] [FNMK] groups, then one FNPR a marker of the mesh)."""
    start = next((n for n, (t, _b) in enumerate(fields) if t in FURN_TAGS), None)
    if start is None:
        return None, None, [], []
    end, groups, fnpr = start, [], []
    while end < len(fields) and fields[end][0] in FURN_TAGS:
        t, b = fields[end]
        if t == 'ENAM':
            groups.append([fields[end]])
        elif t == 'FNPR':
            fnpr.append(b)
        elif groups:
            groups[-1].append(fields[end])
        end += 1
    return start, end, groups, fnpr


def _furn_decode(fields, key_of, name_of=None):
    """[{type, points, disabled, keyword}] one a marker of the mesh, in order (the game's 572 furniture: 1-6 each)."""
    _s, _e, groups, fnpr = _furn_block(fields)
    rows = []
    for b in fnpr:
        ty, pts = struct.unpack_from('<HH', b, 0) if len(b) >= 4 else (0, 0)
        rows.append({'type': ty, 'points': pts, 'disabled': 0, 'keyword': ''})
    for g in groups:
        idx = struct.unpack_from('<I', g[0][1], 0)[0] if len(g[0][1]) >= 4 else 0
        while idx >= len(rows) and idx < 24:
            rows.append({'type': 0, 'points': 0, 'disabled': 0, 'keyword': '', 'nofnpr': True})
        if idx >= len(rows):
            continue
        for t, b in g[1:]:
            if t == 'NAM0' and len(b) >= 4:
                rows[idx]['disabled'] = struct.unpack_from('<H', b, 2)[0]
            elif t == 'FNMK' and len(b) == 4:
                rows[idx]['keyword'] = _named(struct.unpack('<I', b)[0], key_of, name_of)
    return rows


def _furn_encode(value, fields, fid_of):
    """The marker block for value: the ENAM groups the record had (their order and NAM0's first two bytes kept), new
    ones for markers given disabled points or a keyword, then one FNPR a marker."""
    _s, _e, groups, fnpr = _furn_block(fields)
    rows = list(value or [])
    k = lambda v: fid_of(v[0] if isinstance(v, list) else v) if v else 0
    out, done = [], set()
    for g in groups:
        idx = struct.unpack_from('<I', g[0][1], 0)[0] if len(g[0][1]) >= 4 else 0
        if idx >= len(rows):
            continue
        row, done = rows[idx], done | {idx}
        out.append(g[0])
        n0 = next((b for t, b in g[1:] if t == 'NAM0'), None)
        if n0 is not None or int(row.get('disabled') or 0):
            nb = bytearray(n0 if n0 is not None and len(n0) >= 4 else bytes(4))
            struct.pack_into('<H', nb, 2, int(row.get('disabled') or 0) & 0xFFFF)
            out.append(('NAM0', bytes(nb)))
        if row.get('keyword'):
            out.append(('FNMK', struct.pack('<I', k(row['keyword']))))
    for idx, row in enumerate(rows):
        if idx in done or not (int(row.get('disabled') or 0) or row.get('keyword')):
            continue
        out += [('ENAM', struct.pack('<I', idx)), ('NAM0', struct.pack('<HH', 0, int(row.get('disabled') or 0) & 0xFFFF))]
        if row.get('keyword'):
            out.append(('FNMK', struct.pack('<I', k(row['keyword']))))
    for n, row in enumerate(rows):
        if row.get('nofnpr') and n >= len(fnpr):
            continue
        b = bytearray(fnpr[n] if n < len(fnpr) and len(fnpr[n]) >= 4 else bytes(4))
        struct.pack_into('<HH', b, 0, int(row.get('type') or 0) & 0xFFFF, int(row.get('points') or 0) & 0xFFFF)
        out.append(('FNPR', bytes(b)))
    return out


MGEF_SOUNDS = {0: 'Sheathe / draw', 1: 'Charge', 2: 'Ready', 3: 'Release', 4: 'Concentration loop', 5: 'On hit'}


def _sndd_decode(fields, key_of, name_of=None):
    """A magic effect's sounds (SNDD: kind u32, sound u32 pairs, one field; measured over the game's 2,108: 0-5)."""
    b = next((b for t, b in fields if t == 'SNDD'), b'')
    return [{'type': struct.unpack_from('<I', b, k)[0], 'sound': _named(struct.unpack_from('<I', b, k + 4)[0], key_of, name_of)}
            for k in range(0, len(b) - 7, 8)]


def _sndd_encode(value, fid_of):
    k = lambda v: fid_of(v[0] if isinstance(v, list) else v) if v else 0
    return b''.join(struct.pack('<II', int(r.get('type') or 0), k(r.get('sound'))) for r in value or [])


def _perk_sections(fields):
    """(where the effects start, [[fields of one effect: PRKE .. PRKF]], where they end)."""
    start = next((n for n, (t, _b) in enumerate(fields) if t == 'PRKE'), None)
    if start is None:
        return len(fields), [], len(fields)
    secs, n = [], start
    while n < len(fields) and fields[n][0] == 'PRKE':
        m = n + 1
        while m < len(fields) and fields[m][0] != 'PRKF':
            m += 1
        secs.append(fields[n:m + 1])
        n = m + 1
    return start, secs, n


def _perk_tabs(sec):
    """An effect's condition tabs in order: [(run-on index (PRKC), [its condition fields])], and where they lie in sec
    (from the first PRKC to the EPFT / PRKF after them; empty: right after DATA)."""
    tabs, start, end = [], None, None
    for k, (t, b) in enumerate(sec):
        if t == 'PRKC':
            start = k if start is None else start
            tabs.append((b[0] if b else 0, []))
            end = k + 1
        elif t in COND_TAGS and tabs:
            tabs[-1][1].append((t, b))
            end = k + 1
    if start is None:
        at = next((k + 1 for k, (t, _b) in enumerate(sec) if t == 'DATA'), 1)
        return tabs, at, at
    return tabs, start, end


def _perkfx_decode(sec, n, key_of, name_of):
    """One perk effect: {_n, type (0 quest stage, 1 ability, 2 entry point), rank, priority, quest, stage, ability,
    entry, function, tabs, conds: [{tab, conds}] (its condition tabs; a condition's _n counts across the effect),
    epft, value, value2, form, fragment (EPF3's fragment index), flags (EPF3's script flags)}."""
    kind, rank, prio = struct.unpack_from('<3B', sec[0][1])
    tabs, j, ctabs = _perk_tabs(sec)[0], 0, []
    for tab, fl in tabs:
        got = []
        for b, x in _cond_groups(fl):
            got.append(cond_decode(b, x, j, key_of, name_of))
            j += 1
        ctabs.append({'tab': tab, 'conds': got})
    row = {'_n': n, 'type': kind, 'rank': rank, 'priority': prio, 'conds': ctabs}
    data = next((b for t, b in sec[1:] if t == 'DATA'), b'')
    fid = lambda v: [key_of(v), name_of(v)] if v else ['', '']
    if kind == 0 and len(data) >= 5:
        q, stage = struct.unpack_from('<IB', data)
        row.update(quest=fid(q), stage=stage)
    elif kind == 1 and len(data) >= 4:
        row['ability'] = fid(struct.unpack_from('<I', data)[0])
    elif kind == 2 and len(data) >= 3:
        row.update(entry=data[0], function=data[1], tabs=data[2])
        epft = next((b[0] for t, b in sec if t == 'EPFT' and b), 0)
        epfd = next((b for t, b in sec if t == 'EPFD'), b'')
        row['epft'] = epft
        if epft == 1 and len(epfd) == 4:
            row['value'] = struct.unpack('<f', epfd)[0]
        elif epft == 2 and len(epfd) == 8:
            row['value'], row['value2'] = struct.unpack('<2f', epfd)
        elif epft in (4, 5) and len(epfd) == 4:
            row['form'] = fid(struct.unpack('<I', epfd)[0])
        e3 = next((b for t, b in sec if t == 'EPF3'), None)
        if e3 is not None and len(e3) == 4:
            row['flags'], row['fragment'] = struct.unpack('<HH', e3)
    return row


def _perkfx_encode(row, old, fid_of):
    """One perk effect's fields back: the one it came from (_n) with its values laid in (its conditions, button
    texts and anything else kept), or a new ability, quest stage or entry point effect."""
    n = row.get('_n')
    kind = int(row.get('type', 1))
    base = [list(f) for f in old[n]] if isinstance(n, int) and 0 <= n < len(old) else None
    if base is None or base[0][1][0] != kind:
        if kind == 2:
            base = [['PRKE', b''], ['DATA', bytes(3)], ['EPFT', bytes([1])], ['EPFD', struct.pack('<f', 1.0)], ['PRKF', b'']]
        else:
            base = [['PRKE', b''], ['DATA', bytes(8 if kind == 0 else 4)], ['PRKF', b'']]
    base[0][1] = struct.pack('<3B', kind, int(row.get('rank', 0)), int(row.get('priority', 0)))
    di = next(k for k, f in enumerate(base) if f[0] == 'DATA')
    if kind == 0:
        q = row.get('quest')
        q = q[0] if isinstance(q, list) else q
        d = bytearray(base[di][1] if len(base[di][1]) == 8 else bytes(8))
        struct.pack_into('<IB', d, 0, fid_of(q) if q else 0, int(row.get('stage', 0)))
        base[di][1] = bytes(d)
    elif kind == 1:
        a = row.get('ability')
        a = a[0] if isinstance(a, list) else a
        base[di][1] = struct.pack('<I', fid_of(a) if a else 0)
    else:
        d = bytearray(base[di][1] if len(base[di][1]) == 3 else bytes(3))
        d[0], d[1] = int(row.get('entry', d[0])) & 0xFF, int(row.get('function', d[1])) & 0xFF
        if 'tabs' in row:
            d[2] = int(row['tabs']) & 0xFF
        base[di][1] = bytes(d)
        epft = next((f[1][0] for f in base if f[0] == 'EPFT' and f[1]), None)
        ei = next((k for k, f in enumerate(base) if f[0] == 'EPFD'), None)
        if ei is not None:
            if epft == 1 and 'value' in row:
                base[ei][1] = struct.pack('<f', float(row['value']))
            elif epft == 2 and 'value' in row:
                base[ei][1] = struct.pack('<2f', float(row['value']), float(row.get('value2', 0)))
            elif epft in (4, 5) and row.get('form'):
                f = row['form'][0] if isinstance(row['form'], list) else row['form']
                base[ei][1] = struct.pack('<I', fid_of(f) if f else 0)
        if d[1] == 9 and epft != 4:
            # (an activate choice: EPFT 4, an optional spell in EPFD, as all the game's are)
            base = [f for f in base if f[0] != 'EPFD']
            et = next((k for k, f in enumerate(base) if f[0] == 'EPFT'), None)
            if et is None:
                base.insert(len(base) - 1, ['EPFT', bytes([4])])
            else:
                base[et][1] = bytes([4])
        e3 = next((k for k, f in enumerate(base) if f[0] == 'EPF3'), None)
        if e3 is None and 'fragment' in row:    # (its fragment index, before EPFD / PRKF)
            e3 = next((k for k, f in enumerate(base) if f[0] in ('EPFD', 'PRKF')), len(base))
            base.insert(e3, ['EPF3', bytes(4)])
        if e3 is not None and len(base[e3][1]) == 4 and ('flags' in row or 'fragment' in row):
            fl, fr = struct.unpack('<HH', base[e3][1])
            base[e3][1] = struct.pack('<HH', int(row.get('flags', fl)) & 0xFFFF, int(row.get('fragment', fr)) & 0xFFFF)
    if isinstance(row.get('conds'), list):
        # (its condition tabs as the page has them: a condition with _n keeps the bytes it came with; a tab left
        # without conditions is left out, as the game's never have one)
        tabs, t0, t1 = _perk_tabs(base)
        old_c = [f for _tab, fl in tabs for f in fl]
        new = []
        for t in row['conds']:
            if t.get('conds'):
                new.append(['PRKC', bytes([int(t.get('tab', 0)) & 0xFF])])
                new += [list(f) for f in conds_encode(t['conds'], old_c, fid_of)]
        base[t0:t1] = new
    return [tuple(f) for f in base]


# ---------- a character's face (kind 'face', path NAM9): shape sliders, presets, skin colour, tint layers ----------
# Measured on all 7,280 NPC_ of the game's plugins: they end ... FTST QNAM NAM9 NAMA, then the tint layers, each
# TINI (u16: the race's layer index) TINC (r, g, b, a bytes) TINV (i32 0-100) TIAS (i16: the race layer's preset,
# its TIRS, or -1 for a colour of its own; with a preset, TINC is that preset's colour (CLFM CNAM): 31,047 of 31,047).
# NAM9: 19 floats, the 18 sliders (-1..1, in facegen.SLIDERS' order: negative end first) and FLT_MAX. NAMA: four i32,
# nose, (unused: -1), eyes, mouth preset (the race's chargen morphs NoseType<n>…). QNAM: skin colour, 3 floats 0-1.
FACE_SLIDERS = (('Nose length', 'short', 'long'), ('Nose height', 'down', 'up'), ('Jaw height', 'up', 'down'),
                ('Jaw width', 'narrow', 'wide'), ('Jaw forward', 'back', 'forward'), ('Cheekbones height', 'down', 'up'),
                ('Cheekbones width', 'in', 'out'), ('Eyes height', 'down', 'up'), ('Eyes apart', 'in', 'out'),
                ('Brows height', 'down', 'up'), ('Brows width', 'in', 'out'), ('Brows forward', 'back', 'forward'),
                ('Mouth height', 'down', 'up'), ('Mouth forward', 'in', 'out'), ('Chin width', 'thin', 'wide'),
                ('Chin height', 'up', 'down'), ('Bite', 'overbite', 'underbite'), ('Eyes depth', 'back', 'forward'))
FACE_PRESETS = (('nose', 0, 'Nose'), ('eyes', 2, 'Eyes'), ('lips', 3, 'Mouth'))
_FLT_MAX = struct.pack('<f', 3.4028234663852886e+38)
_TINT_TAGS = ('TINI', 'TINC', 'TINV', 'TIAS')


def _face_layers(fields):
    """(start, end, [[TINI, TINC, TINV, TIAS bytes]]) of a character's tint layers (start = end = where none)."""
    start = next((n for n, (t, _b) in enumerate(fields) if t == 'TINI'), None)
    if start is None:
        return None, None, []
    rows, n = [], start
    while n + 3 < len(fields) + 0 and tuple(t for t, _b in fields[n:n + 4]) == _TINT_TAGS:
        rows.append([b for _t, b in fields[n:n + 4]])
        n += 4
    return start, n, rows


def _face_decode(fields):
    f = {}
    for t, b in fields:
        f.setdefault(t, b)
    nam9 = f.get('NAM9') or b''
    sliders = [struct.unpack_from('<f', nam9, 4 * k)[0] if 4 * k + 4 <= len(nam9) else 0.0 for k in range(len(FACE_SLIDERS))]
    nama = f.get('NAMA')
    presets = ({name: struct.unpack_from('<i', nama, 4 * k)[0] for name, k, _l in FACE_PRESETS}
               if nama and len(nama) >= 16 else None)
    q = f.get('QNAM')
    skin = ('#%02x%02x%02x' % tuple(max(0, min(255, int(round(c * 255)))) for c in struct.unpack_from('<3f', q))
            if q and len(q) >= 12 else '')
    layers = []
    for n, (ti, tc, tv, ta) in enumerate(_face_layers(fields)[2]):
        layers.append({'_n': n, 'index': struct.unpack('<H', ti[:2])[0], 'color': _hex(tc), 'value': struct.unpack('<i', tv[:4])[0],
                       'preset': struct.unpack('<h', ta[:2])[0]})
    return {'sliders': sliders, 'presets': presets, 'skin': skin, 'layers': layers}


def _face_apply(fields, value, where):
    fields = list(fields)

    def put(tag, b, keep=None):
        for n, (t, _x) in enumerate(fields):
            if t == tag:
                fields[n] = (tag, b)
                return
        fields.insert(where(tag, fields), (tag, b))
    old = _face_decode(fields)
    f = {}
    for t, b in fields:
        f.setdefault(t, b)
    sliders = value.get('sliders', old['sliders'])
    if [float(x) for x in sliders] != old['sliders']:
        b = bytearray(f.get('NAM9') or (bytes(4 * len(FACE_SLIDERS)) + _FLT_MAX))
        for k, x in enumerate(sliders[:len(FACE_SLIDERS)]):
            struct.pack_into('<f', b, 4 * k, max(-1.0, min(1.0, float(x))))
        put('NAM9', bytes(b))
    presets = value.get('presets', old['presets'])
    if presets and presets != old['presets']:
        b = bytearray(f.get('NAMA') or struct.pack('<4i', 0, -1, 0, 0))
        for name, k, _l in FACE_PRESETS:
            struct.pack_into('<i', b, 4 * k, int(presets.get(name, struct.unpack_from('<i', b, 4 * k)[0])))
        put('NAMA', bytes(b))
    skin = value.get('skin', old['skin'])
    if skin and skin.lower() != old['skin']:
        put('QNAM', struct.pack('<3f', *[c / 255.0 for c in _unhex(skin)]))
    layers = value.get('layers', old['layers'])
    start, end, rows = _face_layers(fields)
    block = []
    for row in layers:
        n = row.get('_n')
        was = rows[n] if isinstance(n, int) and 0 <= n < len(rows) else None
        tc = bytearray(was[1] if was and len(was[1]) == 4 else b'\0\0\0\0')
        tc[:3] = _unhex(row.get('color') or '#000000')
        block += [('TINI', struct.pack('<H', int(row['index']))), ('TINC', bytes(tc)),
                  ('TINV', struct.pack('<i', max(0, min(100, int(row.get('value', 100)))))),
                  ('TIAS', struct.pack('<h', int(row.get('preset', -1)) if row.get('preset') is not None else -1))]
    if start is None:
        start = end = where('TINI', fields)
    fields[start:end] = block
    return fields


def _order_at(rtype, fields, tag):
    """Where a field the record hasn't got goes in fields, by ORDER (after the last field that comes before it)."""
    order = ORDER.get(rtype) or []
    if tag not in order:
        return len(fields)
    before, at = set(order[:order.index(tag)]), 0
    for n, (t, _b) in enumerate(fields):
        if t in before:
            at = n + 1
    return at


# ---------- a race's head data (kind 'racehead', path NAM0): for each sex, after a NAM0 and its MNAM / FNAM ----------
# Measured on all 240 races of the game's plugins: NAM0, MNAM|FNAM, (INDX HEAD)* head parts, (MPAI MPAV)* morph
# presets, RPRM|RPRF* race presets (NPC_), AHCM|AHCF* hair colours, FTSM|FTSF* face texture sets, DFTM|DFTF the
# default one, then tint layers: TINI index, TINT mask, TINP its kind (most), TIND default colour (half), then
# (TINC colour, TINV amount 0-1, TIRS preset index)*. Male first; the head data ends at NAM8 / RNAM or the record's end.
TINT_KINDS = {0: 'None', 1: 'Lips', 2: 'Cheeks', 3: 'Eyeliner', 4: 'Upper eye socket', 5: 'Lower eye socket',
              6: 'Skin tone', 7: 'Paint', 8: 'Laugh lines', 9: 'Lower cheeks', 10: 'Nose', 11: 'Chin', 12: 'Neck',
              13: 'Forehead', 14: 'Dirt'}
HEAD_SEX = {'male': ('MNAM', 'RPRM', 'AHCM', 'FTSM', 'DFTM'), 'female': ('FNAM', 'RPRF', 'AHCF', 'FTSF', 'DFTF')}
_HEAD_TAGS = {'NAM0', 'MNAM', 'FNAM', 'INDX', 'HEAD', 'MPAI', 'MPAV', 'RPRM', 'RPRF', 'AHCM', 'AHCF', 'FTSM', 'FTSF',
              'DFTM', 'DFTF', 'TINI', 'TINT', 'TINP', 'TIND', 'TINC', 'TINV', 'TIRS'}


def _race_head(fields):
    """(where the head data starts, {'male' | 'female': its fields, NAM0 first}, where it ends)."""
    start = next((n for n, (t, _b) in enumerate(fields) if t == 'NAM0'), None)
    if start is None:
        at = next((n for n, (t, _b) in enumerate(fields) if t in ('NAM8', 'RNAM')), len(fields))
        return at, {}, at
    secs, n, cur = {}, start, None
    while n < len(fields) and fields[n][0] in _HEAD_TAGS:
        t = fields[n][0]
        if t == 'NAM0' and n + 1 < len(fields) and fields[n + 1][0] in ('MNAM', 'FNAM'):
            cur = secs.setdefault('male' if fields[n + 1][0] == 'MNAM' else 'female', [])
        if cur is None:
            break
        cur.append(fields[n])
        n += 1
    return start, secs, n


def _race_head_parts(sec):
    """One sex's head data in groups: {parts: [[INDX, HEAD…]], morphs: [fields], RP…: [bytes], layers: [[TINI…]],
    other: [fields]} (other: anything not in the layout above, kept at the end)."""
    g = {'parts': [], 'morphs': [], 'presets': [], 'hairs': [], 'faces': [], 'face': None, 'layers': [], 'other': []}
    by = {'RPRM': 'presets', 'RPRF': 'presets', 'AHCM': 'hairs', 'AHCF': 'hairs', 'FTSM': 'faces', 'FTSF': 'faces'}
    for t, b in sec[2:]:
        if t == 'INDX':
            g['parts'].append([(t, b)])
        elif t == 'HEAD' and g['parts'] and len(g['parts'][-1]) == 1 and not g['layers']:
            g['parts'][-1].append((t, b))
        elif t in ('MPAI', 'MPAV') and not g['layers']:
            g['morphs'].append((t, b))
        elif t in by and not g['layers']:
            g[by[t]].append(b)
        elif t in ('DFTM', 'DFTF') and g['face'] is None and not g['layers']:
            g['face'] = b
        elif t == 'TINI':
            g['layers'].append([(t, b)])
        elif t in ('TINT', 'TINP', 'TIND', 'TINC', 'TINV', 'TIRS') and g['layers']:
            g['layers'][-1].append((t, b))
        else:
            g['other'].append((t, b))
    return g


def _race_head_decode(sec, key_of, name_of):
    """One sex: {parts: [{_n, index, part}], presets, hairs, faces: [[key, name]], face: [key, name] | None,
    tints: [{_n, index, mask, kind, color, presets: [{color, value, index}]}], morphs: how many morph presets (kept)}."""
    g = _race_head_parts(sec)
    fid = lambda b: [key_of(v), name_of(v)] if (v := struct.unpack('<I', b)[0]) else ['', '']
    parts = [{'_n': n, 'index': struct.unpack('<I', p[0][1])[0], 'part': fid(p[1][1]) if len(p) > 1 else None}
             for n, p in enumerate(g['parts'])]
    tints = []
    for n, lay in enumerate(g['layers']):
        row = {'_n': n, 'index': struct.unpack('<H', lay[0][1])[0], 'mask': '', 'kind': None, 'color': None, 'presets': []}
        for t, b in lay[1:]:
            if t == 'TINT':
                row['mask'] = b.rstrip(b'\0').decode('cp1252', 'replace')
            elif t == 'TINP':
                row['kind'] = struct.unpack('<H', b)[0]
            elif t == 'TIND':
                row['color'] = fid(b)
            elif t == 'TINC':
                row['presets'].append({'color': fid(b), 'value': None, 'index': None})
            elif t == 'TINV' and row['presets']:
                row['presets'][-1]['value'] = struct.unpack('<f', b)[0]
            elif t == 'TIRS' and row['presets']:
                row['presets'][-1]['index'] = struct.unpack('<H', b)[0]
        tints.append(row)
    return {'parts': parts, 'presets': [fid(b) for b in g['presets']], 'hairs': [fid(b) for b in g['hairs']],
            'faces': [fid(b) for b in g['faces']], 'face': fid(g['face']) if g['face'] is not None else None,
            'tints': tints, 'morphs': len(g['morphs']) // 2}


def _race_head_encode(sex, row, old, fid_of, next_preset):
    """One sex's head data back from its row: its morph presets (and anything not shown) kept from the one it was."""
    mark, rp, ahc, fts, dft = HEAD_SEX[sex]
    g = _race_head_parts(old) if old else _race_head_parts([])
    key = lambda v: v[0] if isinstance(v, list) else (v or '')
    fid = lambda v: struct.pack('<I', fid_of(key(v)) if key(v) else 0)
    out = [('NAM0', b''), (mark, b'')]
    parts = row.get('parts') or []
    used = [int(p['index']) for p in parts if p.get('index') is not None]
    for p in parts:
        if p.get('index') is None:
            p = dict(p, index=max(used, default=-1) + 1)
            used.append(p['index'])
        out.append(('INDX', struct.pack('<I', int(p['index']))))
        if p.get('part') is not None:
            out.append(('HEAD', fid(p['part'])))
    out += g['morphs']
    out += [(rp, fid(v)) for v in row.get('presets') or []]
    out += [(ahc, fid(v)) for v in row.get('hairs') or []]
    out += [(fts, fid(v)) for v in row.get('faces') or []]
    if row.get('face') is not None:
        out.append((dft, fid(row['face'])))
    tints = row.get('tints') or []
    used = [int(x['index']) for x in tints if x.get('index') is not None]
    for x in tints:
        index = x.get('index')
        if index is None:
            index = max(used, default=0) + 1
            used.append(index)
        out += [('TINI', struct.pack('<H', int(index))),
                ('TINT', str(x.get('mask') or '').encode('cp1252', 'replace') + b'\0')]
        if x.get('kind') is not None:
            out.append(('TINP', struct.pack('<H', int(x['kind']))))
        if x.get('color') is not None:
            out.append(('TIND', fid(x['color'])))
        for pr in x.get('presets') or []:
            out.append(('TINC', fid(pr.get('color'))))
            if pr.get('value') is not None:
                out.append(('TINV', struct.pack('<f', float(pr['value']))))
            out.append(('TIRS', struct.pack('<H', int(pr['index']) if pr.get('index') is not None else next_preset())))
    return out + g['other']


def _race_head_apply(fields, value, fid_of):
    """The record's fields with its head data (value: {male, female}, either None for none) laid in."""
    start, secs, end = _race_head(fields)
    seen = [struct.unpack('<H', b)[0] for sec in secs.values() for t, b in sec if t == 'TIRS' and len(b) == 2]
    top = [max(seen, default=0)]

    def next_preset():
        top[0] += 1
        return top[0]
    block = []
    for sex in ('male', 'female'):
        row = (value or {}).get(sex)
        if row is not None:
            block += _race_head_encode(sex, row, secs.get(sex), fid_of, next_preset)
    return fields[:start] + block + fields[end:]

EFFECTS = ('EFID', 'Effects', 'effects', [('effect', '<I', 0, 'Effect', 'fid'), ('magnitude', '<f', 0, 'Magnitude', 'float'),
                                       ('area', '<I', 4, 'Area', 'int'), ('duration', '<I', 8, 'Duration (s)', 'int')])
CAST = {0: 'Constant', 1: 'Fire and forget', 2: 'Concentration', 3: 'Scroll'}
DELIVERY = {0: 'Self', 1: 'Touch', 2: 'Aimed', 3: 'Target actor', 4: 'Target location'}
SPELL = [('SPIT', [('cost', '<I', 0, 'Cost', 'int'),
                   ('flags', '<I', 4, 'Flags', 'flags', {0x1: 'Cost set by hand', 0x80000: 'Area ignores line of sight',
                                                          0x200000: "Can't be absorbed or reflected", 0x800000: 'No dual casting'}),
                   ('type', '<I', 8, 'Type', 'enum', {0: 'Spell', 1: 'Disease', 2: 'Power', 3: 'Lesser power', 4: 'Ability',
                                                       5: 'Poison', 10: 'Addiction', 11: 'Voice'}),
                   ('charge', '<f', 12, 'Charge time (s)', 'float'), ('cast', '<I', 16, 'Cast', 'enum', CAST),
                   ('delivery', '<I', 20, 'Delivery', 'enum', DELIVERY), ('duration', '<f', 24, 'Cast duration (s)', 'float'),
                   ('range', '<f', 28, 'Range', 'float'), ('perk', '<I', 32, 'Half cost with', 'fid')]),
         ('ETYP', 'Equipped in', 'fid'), ('DESC', 'Description', 'lstring')]
SHOW['ALCH'] = [NAME, ('DATA', [('weight', '<f', 0, 'Weight', 'float')]),
                ('ENIT', [('value', '<i', 0, 'Value', 'int'),
                          ('flags', '<I', 4, 'Flags', 'flags', {0x1: 'Value set by hand', 0x2: 'Food', 0x10000: 'Medicine', 0x20000: 'Poison'}),
                          ('addiction', '<I', 8, 'Addiction', 'fid'), ('chance', '<f', 12, 'Addiction chance', 'float')]),
                ('KWDA', 'Keywords', 'fids'), EFFECTS]
SHOW['INGR'] = [NAME, ('DATA', VALUE_WEIGHT),
                ('ENIT', [('cost', '<i', 0, 'Ingredient value', 'int'), ('flags', '<I', 4, 'Flags', 'flags', {0x1: 'Value set by hand', 0x2: 'Food'})]),
                ('KWDA', 'Keywords', 'fids'), EFFECTS]
SHOW['SPEL'] = [NAME] + SPELL + [EFFECTS]
SHOW['SCRL'] = [NAME, ('DATA', VALUE_WEIGHT)] + SPELL + [('KWDA', 'Keywords', 'fids'), EFFECTS]
SHOW['ENCH'] = [NAME, ('ENIT', [('cost', '<i', 0, 'Cost', 'int'),
                                ('flags', '<I', 4, 'Flags', 'flags', {0x1: 'Cost set by hand', 0x4: 'Longer on recast'}),
                                ('cast', '<I', 8, 'Cast', 'enum', CAST), ('charge', '<i', 12, 'Charge', 'int'),
                                ('delivery', '<I', 16, 'Delivery', 'enum', DELIVERY),
                                ('type', '<I', 20, 'Type', 'enum', {6: 'Enchantment', 12: 'Staff enchantment'}),
                                ('base', '<I', 28, 'Base enchantment', 'fid'), ('worn', '<I', 32, 'Only on (list)', 'fid')]),
                EFFECTS]
LEVELED_HOW = ('LVLF', [('flags', '<B', 0, 'How it picks', 'flags', {1: 'From all levels up to the player\'s', 2: 'Each of the count', 4: 'Use all'})])
SHOW['LVLN'] = [('LVLD', [('none', '<B', 0, 'Chance of nothing (%)', 'int')]), LEVELED_HOW,
                ('LVLO', 'Entries', 'list', [('level', '<H', 0, 'Level', 'int'), ('item', '<I', 4, 'Character', 'fid'), ('count', '<H', 8, 'Count', 'int')])]
SHOW['LVSP'] = [('LVLD', [('none', '<B', 0, 'Chance of nothing (%)', 'int')]), LEVELED_HOW,
                ('LVLO', 'Entries', 'list', [('level', '<H', 0, 'Level', 'int'), ('item', '<I', 4, 'Spell', 'fid'), ('count', '<H', 8, 'Count', 'int')])]
SHOW['OTFT'] = [('INAM', 'Wears', 'fids')]
SHOW['FLST'] = [('LNAM', 'Forms', 'fids')]
SHOW['GLOB'] = [('FNAM', [('kind', '<B', 0, 'Type', 'enum', {115: 'Short', 108: 'Long', 102: 'Float'})]),
                ('FLTV', [('value', '<f', 0, 'Value', 'float')])]
SHOW['KYWD'] = [('CNAM', [('r', '<B', 0, 'Red', 'int'), ('g', '<B', 1, 'Green', 'int'), ('b', '<B', 2, 'Blue', 'int')])]
SHOW['CLAS'] = [NAME, ('DATA', [('teaches', '<b', 4, 'Trainer of', 'enum', dict([(-1, 'None')] + list(enumerate(SKILL_ORDER)))),
                                ('maxtrain', '<B', 5, 'Trains up to', 'int'),
                                ('hw', '<B', 32, 'Health weight', 'int'), ('mw', '<B', 33, 'Magicka weight', 'int'),
                                ('sw', '<B', 34, 'Stamina weight', 'int'), ('bleed', '<f', 24, 'Bleedout at', 'float'),
                                ('voice', '<I', 28, 'Voice points', 'int')] +
                               [('w%d' % n, '<B', 6 + n, s + ' weight', 'int') for n, s in enumerate(SKILL_ORDER)]),
                ('DESC', 'Description', 'lstring')]
ARCHETYPES = {0: 'Value modifier', 1: 'Script', 2: 'Dispel', 3: 'Cure disease', 4: 'Absorb', 5: 'Dual value modifier',
              6: 'Calm', 7: 'Demoralize', 8: 'Frenzy', 9: 'Disarm', 10: 'Command summoned', 11: 'Invisibility', 12: 'Light',
              15: 'Lock', 16: 'Open', 17: 'Bound weapon', 18: 'Summon creature', 19: 'Detect life', 20: 'Telekinesis',
              21: 'Paralysis', 22: 'Reanimate', 23: 'Soul trap', 24: 'Turn undead', 25: 'Guide', 26: 'Werewolf feed',
              27: 'Cure paralysis', 28: 'Cure addiction', 29: 'Cure poison', 30: 'Concussion', 31: 'Value and parts',
              32: 'Accumulate magnitude', 33: 'Stagger', 34: 'Peak value modifier', 35: 'Cloak', 36: 'Werewolf',
              37: 'Slow time', 38: 'Rally', 39: 'Enhance weapon', 40: 'Spawn hazard', 41: 'Etherealize', 42: 'Banish',
              43: 'Spawn scripted ref', 44: 'Disguise', 45: 'Grab actor', 46: 'Vampire lord'}
MGEF_FLAGS = {0x1: 'Hostile', 0x2: 'Recover', 0x4: 'Detrimental', 0x10: 'No hit event', 0x100: 'Dispel with keywords',
              0x200: 'No duration', 0x400: 'No magnitude', 0x800: 'No area', 0x1000: 'Effect persists',
              0x4000: 'Gory visuals', 0x8000: 'Hidden', 0x20000: 'No recast', 0x200000: 'Power affects magnitude',
              0x400000: 'Power affects duration', 0x4000000: 'Painless', 0x8000000: 'No hit effect',
              0x10000000: 'No death dispel'}
SHOW['MGEF'] = [NAME, ('DATA', [('flags', '<I', 0, 'Flags', 'flags', MGEF_FLAGS), ('cost', '<f', 4, 'Base cost', 'float'),
                                ('archetype', '<I', 64, 'Archetype', 'enum', ARCHETYPES),
                                ('av', '<i', 68, 'Actor value (number)', 'int'),
                                ('skill', '<i', 12, 'School', 'enum', SKILLS), ('level', '<I', 40, 'Lowest skill level', 'int'),
                                ('cast', '<I', 80, 'Cast', 'enum', CAST), ('delivery', '<I', 84, 'Delivery', 'enum', DELIVERY),
                                ('item', '<I', 8, 'Goes with (summon, light…)', 'fid'),
                                ('projectile', '<I', 72, 'Projectile', 'fid'), ('explosion', '<I', 76, 'Explosion', 'fid'),
                                ('ability', '<I', 128, 'Equip ability', 'fid'), ('perk', '<I', 136, 'Perk to apply', 'fid'),
                                ('hitshader', '<I', 32, 'Hit shader', 'fid'), ('castart', '<I', 92, 'Casting art', 'fid'),
                                ('hitart', '<I', 96, 'Hit art', 'fid'), ('skillmult', '<f', 104, 'Skill use ×', 'float')]),
                ('DNAM', 'Description', 'lstring'), ('KWDA', 'Keywords', 'fids'), ('CTDA', 'Only when', 'conds')]
SHOW['LIGH'] = [NAME, ('DATA', [('radius', '<I', 4, 'Radius', 'int'), ('r', '<B', 8, 'Red', 'int'), ('g', '<B', 9, 'Green', 'int'),
                                ('b', '<B', 10, 'Blue', 'int'),
                                ('flags', '<I', 12, 'Flags', 'flags', {0x1: 'Dynamic', 0x2: 'Can be carried', 0x4: 'Negative',
                                                                       0x8: 'Flickers', 0x20: 'Off by default', 0x40: 'Flickers slowly',
                                                                       0x80: 'Pulses', 0x400: 'Spotlight shadow',
                                                                       0x800: 'Hemisphere shadow', 0x1000: 'Omni shadow',
                                                                       0x2000: 'Portal-strict'}),
                                ('falloff', '<f', 16, 'Falloff', 'float'), ('fov', '<f', 20, 'Field of view', 'float'),
                                ('period', '<f', 28, 'Flicker period', 'float'), ('time', '<i', 0, 'Burns for (s, -1 always)', 'int'),
                                ('value', '<I', 40, 'Value', 'int'), ('weight', '<f', 44, 'Weight', 'float')]),
                ('FNAM', [('fade', '<f', 0, 'Fade', 'float')]), ('SNAM', 'Sound', 'fid')]
SHOW['STAT'] = [('DNAM', [('angle', '<f', 0, 'Snow/dirt angle', 'float'), ('material', '<I', 4, 'Material', 'fid')])]
SHOW['DOOR'] = [NAME, ('FNAM', [('flags', '<B', 0, 'Flags', 'flags', {0x2: 'Automatic', 0x4: 'Hidden', 0x8: 'Minimal use', 0x10: 'Sliding'})]),
                ('SNAM', 'Open sound', 'fid'), ('ANAM', 'Close sound', 'fid'), ('BNAM', 'Loop sound', 'fid')]
SHOW['ACTI'] = [NAME, ('RNAM', 'Activate text', 'lstring'), ('KNAM', 'Interaction keyword', 'fid'), ('SNAM', 'Sound', 'fid'),
                ('VNAM', 'Activate sound', 'fid'), ('WNAM', 'Water', 'fid'), ('KWDA', 'Keywords', 'fids')]
SEASONS = ('PFPC', [('spring', '<B', 0, 'Spring (%)', 'int'), ('summer', '<B', 1, 'Summer (%)', 'int'),
                    ('fall', '<B', 2, 'Autumn (%)', 'int'), ('winter', '<B', 3, 'Winter (%)', 'int')])
SHOW['FLOR'] = [NAME, ('PFIG', 'Gives', 'fid'), ('SNAM', 'Harvest sound', 'fid'), SEASONS, ('RNAM', 'Activate text', 'lstring')]
SHOW['TREE'] = [NAME, ('PFIG', 'Gives', 'fid'), ('SNAM', 'Harvest sound', 'fid'), SEASONS]
SHOW['APPA'] = [NAME, ('QUAL', [('quality', '<I', 0, 'Quality', 'enum', {0: 'Novice', 1: 'Apprentice', 2: 'Journeyman', 3: 'Expert', 4: 'Master'})]),
                ('DATA', VALUE_WEIGHT), ('DESC', 'Description', 'lstring')]
SHOW['FURN'] = [NAME, ('KNAM', 'Interaction keyword', 'fid'),
                ('WBDT', [('bench', '<B', 0, 'Workbench', 'enum', {0: 'None', 1: 'Create object', 2: 'Smithing weapon', 3: 'Enchanting',
                                                                   4: 'Enchanting experiment', 5: 'Alchemy', 6: 'Alchemy experiment',
                                                                   7: 'Smithing armour'}),
                          ('skill', '<b', 1, 'Uses skill', 'enum', SKILLS)]),
                ('NAM1', 'Spell', 'fid'), ('KWDA', 'Keywords', 'fids')]
CRIME_FLAGS = {0x1: 'Hidden from the player', 0x2: 'Special combat', 0x40: 'Tracks crime', 0x80: 'Ignores murder',
               0x100: 'Ignores assault', 0x200: 'Ignores stealing', 0x400: 'Ignores trespass',
               0x800: 'Doesn\'t report crimes on members', 0x1000: 'Default crime gold', 0x2000: 'Ignores pickpocket',
               0x4000: 'Vendor', 0x8000: 'Can be an owner', 0x10000: 'Ignores werewolves'}
VENDOR_PLACE = {0: 'Near a thing', 1: 'In a cell', 2: 'Near its package start', 3: 'Near its editor place', 12: 'Near itself'}
SHOW['FACT'] = [NAME, ('DATA', [('flags', '<I', 0, 'Flags', 'flags', CRIME_FLAGS)]),
                ('XNAM', 'Relations', 'list', [('faction', '<I', 0, 'Faction', 'fid'), ('mod', '<i', 4, 'Modifier', 'int'),
                                               ('reaction', '<I', 8, 'Reaction (0 neutral 1 enemy 2 ally 3 friend)', 'int')]),
                ('CRVA', [('arrest', '<B', 0, 'Arrests', 'int'), ('aos', '<B', 1, 'Attacks on sight', 'int'),
                          ('murder', '<H', 2, 'Murder bounty', 'int'), ('assault', '<H', 4, 'Assault bounty', 'int'),
                          ('trespass', '<H', 6, 'Trespass bounty', 'int'), ('pickpocket', '<H', 8, 'Pickpocket bounty', 'int'),
                          ('steal', '<f', 12, 'Stealing ×', 'float'), ('escape', '<H', 16, 'Escape bounty', 'int'),
                          ('werewolf', '<H', 18, 'Werewolf bounty', 'int')]),
                ('JAIL', 'Jail marker', 'fid'), ('WAIT', 'Follower wait marker', 'fid'), ('STOL', 'Stolen goods chest', 'fid'),
                ('PLCN', 'Player\'s things chest', 'fid'), ('CRGR', 'Crime group (list)', 'fid'), ('JOUT', 'Jail outfit', 'fid'),
                ('VEND', 'Vendor buys (list)', 'fid'), ('VENC', 'Vendor chest', 'fid'),
                ('VENV', [('open', '<H', 0, 'Vendor opens (hour)', 'int'), ('close', '<H', 2, 'Vendor closes (hour)', 'int'),
                          ('radius', '<I', 4, 'Vendor radius', 'int'), ('stolen', '<B', 8, 'Only buys stolen goods', 'int'),
                          ('inverted', '<B', 9, 'Buys all but the list', 'int')]),
                ('PLVD', [('where', '<I', 0, 'Vendor sells', 'enum', VENDOR_PLACE), ('target', '<I', 4, 'Vendor sells at', 'fid')])]
SHOW['SHOU'] = [NAME, ('SNAM', 'Words', 'list', [('word', '<I', 0, 'Word', 'fid'), ('spell', '<I', 4, 'Spell', 'fid'),
                                                 ('recovery', '<f', 8, 'Recovery (s)', 'float')]),
                ('MDOB', 'Menu display', 'fid'), ('DESC', 'Description', 'lstring')]
SHOW['WOOP'] = [NAME, ('TNAM', 'Translation', 'lstring')]
SHOW['TXST'] = [('TX00', 'Diffuse', 'str'), ('TX01', 'Normal', 'str'), ('TX02', 'Glow / skin', 'str'), ('TX03', 'Height', 'str'),
                ('TX04', 'Environment', 'str'), ('TX05', 'Environment mask', 'str'), ('TX06', 'Multilayer', 'str'),
                ('TX07', 'Specular / back light', 'str')]
SHOW['ARMA'] = [('RNAM', 'Race', 'fid'), ('MODL', 'Other races', 'fids'),
                ('BOD2', [('slots', '<I', 0, 'Body slots', 'flags', BODY)]),
                ('MOD2', 'Male model', 'str'), ('MOD3', 'Female model', 'str'), ('MOD4', 'Male 1st person', 'str'),
                ('MOD5', 'Female 1st person', 'str'), ('NAM0', 'Male skin', 'fid'), ('NAM1', 'Female skin', 'fid'),
                ('SNDD', 'Footsteps', 'fid')]
SHOW['MSTT'] = [NAME, ('DATA', [('flags', '<B', 0, 'Flags', 'flags', {1: 'On the local map'})]), ('SNAM', 'Sound', 'fid')]
SHOW['MESG'] = [NAME, ('DESC', 'Text', 'lstring'), ('DNAM', [('flags', '<I', 0, 'Flags', 'flags', {1: 'Message box', 2: 'Shows by itself'})]),
                ('TNAM', [('time', '<I', 0, 'Shows for (s)', 'int')]), ('QNAM', 'Quest', 'fid'), ('ITXT', 'Buttons', 'buttons')]
SHOW['ECZN'] = [('DATA', [('owner', '<I', 0, 'Owner', 'fid'), ('location', '<I', 4, 'Location', 'fid'),
                          ('rank', '<b', 8, 'Rank', 'int'), ('min', '<b', 9, 'Lowest level', 'int'),
                          ('flags', '<B', 10, 'Flags', 'flags', {1: 'Never resets', 2: 'Match the player below lowest', 4: 'No combat boundary'}),
                          ('max', '<b', 11, 'Highest level', 'int')])]
SHOW['SOUN'] = [('SDSC', 'Sound descriptor', 'fid')]
SHOW['EQUP'] = [('PNAM', 'Counts as', 'fids'), ('DATA', [('flags', '<I', 0, 'Flags', 'flags', {1: 'Use all parents', 2: 'Parents optional'})])]
SHOW['HAZD'] = [NAME, ('DATA', [('limit', '<I', 0, 'Limit', 'int'), ('radius', '<f', 4, 'Radius', 'float'),
                                ('life', '<f', 8, 'Lasts (s)', 'float'), ('interval', '<f', 16, 'Hits every (s)', 'float'),
                                ('spell', '<I', 24, 'Spell', 'fid'), ('light', '<I', 28, 'Light', 'fid'), ('sound', '<I', 36, 'Sound', 'fid')])]
SHOW['EXPL'] = [NAME, ('DATA', [('force', '<f', 24, 'Force', 'float'), ('damage', '<f', 28, 'Damage', 'float'),
                                ('radius', '<f', 32, 'Radius', 'float'), ('light', '<I', 0, 'Light', 'fid'),
                                ('sound', '<I', 4, 'Sound', 'fid'), ('placed', '<I', 16, 'Places', 'fid'),
                                ('projectile', '<I', 20, 'Spawns projectile', 'fid')]),
                ('EITM', 'Enchantment', 'fid')]
SHOW['PROJ'] = [NAME, ('DATA', [('speed', '<f', 8, 'Speed', 'float'), ('gravity', '<f', 4, 'Gravity', 'float'),
                                ('range', '<f', 12, 'Range', 'float'), ('lifetime', '<f', 76, 'Lifetime (s)', 'float'),
                                ('force', '<f', 52, 'Impact force', 'float'), ('light', '<I', 16, 'Light', 'fid'),
                                ('explosion', '<I', 36, 'Explosion', 'fid'), ('sound', '<I', 40, 'Sound', 'fid')])]
SHOW['LCTN'] = [NAME, ('PNAM', 'Inside (location)', 'fid'), ('NAM1', 'Music', 'fid'), ('FNAM', 'Unreported crime faction', 'fid'),
                ('MNAM', 'Map marker (reference)', 'fid'), ('NAM0', 'Horse marker (reference)', 'fid'),
                ('RNAM', [('radius', '<f', 0, 'Radius', 'float')]), ('KWDA', 'Keywords', 'fids')]
QUEST_FLAGS = {0x1: 'Starts with the game', 0x4: 'Hello topic: idle', 0x8: 'Stages can repeat', 0x100: 'Runs once',
               0x200: 'Not in dialogue export', 0x400: 'Warn if an alias doesn\'t fill', 0x1000: 'Conditions again on repeat',
               0x2000: 'Keeps instance data', 0x4000: 'Want dormant', 0x8000: 'Has dialogue data'}
QUEST_TYPES = {0: 'None', 1: 'Main quest', 2: 'Mages\' Guild', 3: 'Thieves\' Guild', 4: 'Dark Brotherhood', 5: 'Companions',
               6: 'Miscellaneous', 7: 'Daedric', 8: 'Side quest', 9: 'Civil War', 10: 'Dawnguard', 11: 'Dragonborn'}
SHOW['QUST'] = [NAME, ('DNAM', [('flags', '<H', 0, 'Flags', 'flags', QUEST_FLAGS), ('priority', '<B', 2, 'Priority', 'int'),
                                ('type', '<I', 8, 'Type', 'enum', QUEST_TYPES)]),
                ('INDX', 'Stages', 'stages'), ('QOBJ', 'Objectives', 'objectives'), ('ALST', 'Aliases', 'aliases')]
TOPIC_CATEGORY = {0: 'Topic', 1: 'Favor', 2: 'Scene', 3: 'Combat', 4: 'Favors', 5: 'Detection', 6: 'Service',
                  7: 'Miscellaneous'}
SHOW['DLBR'] = [('QNAM', 'Quest', 'fid'), ('SNAM', 'Starting topic', 'fid'),
                ('DNAM', [('flags', '<I', 0, 'Flags', 'flags', {1: 'Top level', 2: 'Blocking', 4: 'Exclusive'})]),
                ('TNAM', [('kind', '<I', 0, 'Kind', 'enum', {0: 'Player', 1: 'Command'})])]
SHOW['DIAL'] = [('FULL', 'Player says', 'lstring'), ('PNAM', [('priority', '<f', 0, 'Priority', 'float')]),
                ('QNAM', 'Quest', 'fid'), ('BNAM', 'Branch', 'fid'),
                ('DATA', [('flags', '<B', 0, 'Flags', 'flags', {1: 'Do all before repeating'}),
                          ('category', '<B', 1, 'Category', 'enum', TOPIC_CATEGORY)])]
INFO_FLAGS = {0x1: 'Goodbye', 0x2: 'Random', 0x4: 'Say once', 0x8: 'Needs the player to start it', 0x10: 'Refusal',
              0x20: 'Random end', 0x40: 'Invisible continue', 0x80: 'Walk away', 0x100: 'Walk away invisible in menu',
              0x200: 'Force subtitle', 0x400: 'Can move while greeting', 0x800: 'No lip file',
              0x1000: 'Needs post-processing', 0x2000: 'Audio output override', 0x4000: 'Spends favour points'}
EMOTIONS = {0: 'Neutral', 1: 'Anger', 2: 'Disgust', 3: 'Fear', 4: 'Sad', 5: 'Happy', 6: 'Surprise', 7: 'Puzzled'}
SHOW['INFO'] = [('RNAM', 'Prompt (the player\'s line, if different)', 'lstring'),
                ('TRDT', 'Lines', 'responses'),
                ('ENAM', [('flags', '<H', 0, 'Flags', 'flags', INFO_FLAGS)]),
                ('CNAM', [('favor', '<B', 0, 'Favour level', 'enum', {0: 'None', 1: 'Small', 2: 'Medium', 3: 'Large'})]),
                ('ANAM', 'Speaker', 'fid'), ('TCLT', 'Then the player can choose', 'fids'), ('TWAT', 'Walk-away topic', 'fid'),
                ('DNAM', 'Shared lines from', 'fid'), ('CTDA', 'Only when', 'conds'),
                ('ONAM', 'Audio output override', 'fid')]
SHOW['PACK'] = [('QNAM', 'Quest', 'fid'), ('PKCU', [('template', '<I', 4, 'Template', 'fid')]),
                ('PSDT', [('month', '<b', 0, 'Month (-1 any)', 'int'),
                          ('weekday', '<b', 1, 'Day', 'enum', {-1: 'Any', 0: 'Sunday', 1: 'Monday', 2: 'Tuesday', 3: 'Wednesday',
                                                               4: 'Thursday', 5: 'Friday', 6: 'Saturday', 7: 'Weekdays',
                                                               8: 'Weekends', 9: 'Mon, Wed, Fri', 10: 'Tue, Thu'}),
                          ('date', '<B', 2, 'Date (0 any)', 'int'), ('hour', '<b', 3, 'From hour (-1 any)', 'int'),
                          ('minute', '<b', 4, 'Minute', 'int'), ('duration', '<i', 8, 'For (minutes)', 'int')]),
                ('PKDT', [('flags', '<I', 0, 'Flags', 'flags', {0x4: 'Must complete', 0x8: 'Maintain speed at goal',
                                                              0x40: 'Unlock doors at start', 0x80: 'Unlock doors at end',
                                                              0x200: 'Continue if PC near', 0x400: 'Once a day',
                                                              0x2000: 'Preferred speed', 0x20000: 'Always sneak',
                                                              0x40000: 'Allow swimming', 0x100000: 'Ignore combat',
                                                              0x200000: 'Weapons unequipped', 0x800000: 'Weapon drawn',
                                                              0x8000000: 'No combat alert', 0x20000000: 'Wear sleep outfit'}),
                          ('speed', '<B', 6, 'Speed', 'enum', {0: 'Walk', 1: 'Jog', 2: 'Run', 3: 'Fast walk'})]),
                ('CNAM', 'Combat style', 'fid'), ('CTDA', 'Only when', 'conds'),
                ('ANAM', 'Data', 'pkdata'), ('PRCB', 'Procedure', 'pktree')]
# A package, as all 7,988 of the game's have it (measured field by field, 28 Nov 2026):
#   EDID VMAD PKDT PSDT [its own conditions: CTDA, never with a CITC] IDLF.. CNAM (combat style) QNAM PKCU
#   data values: PKCU's count of (ANAM type, one value field: CNAM bool/int/float/object list, PLDT location,
#     PTDA target, PDTO/TPIC topic; 10 object lists have none), then one UNAM a value (its data input's index)
#   XNAM, then the procedure tree (only in packages without a template: 246): branches in pre-order, each ANAM type,
#     CITC (its conditions' count: all 1,683 agree), CTDA…, then PRCB (children, flags) for Sequence / Stacked /
#     Simultaneous / Random, or PNAM procedure, FNAM flags, PKC2 data input indexes (0xFF none), PFO2 / PFOR
#     overrides; then the data inputs' names (UNAM index, BNAM name, PNAM public)
#   POBA / POEA / POCA (begin, end, change: idle, old script data, topic)
# So the package's own conditions are the run before PKCU; every branch's follows its CITC. A package made from a
# template has the template's data inputs by index (all 7,660: the same indexes, the same types) and no tree.
PACK_TREE_TAGS = ('ANAM', 'CITC', 'CTDA', 'CIS1', 'CIS2', 'PRCB', 'PNAM', 'FNAM', 'PKC2', 'PFO2', 'PFOR')
PACK_COMPOSITES = ('Sequence', 'Stacked', 'Simultaneous', 'Random')
PACK_LOCATION = {0: 'Near a reference', 1: 'In a cell', 2: 'Near where it starts', 3: 'Near its editor location',
                 4: 'Near an object', 5: 'Near an object type', 6: 'Near a linked reference', 7: 'At the package location',
                 8: 'A reference alias', 9: 'A location alias', 10: 'Kind 10', 11: 'Kind 11', 12: 'Near itself'}
PACK_TARGET = {0: 'A reference', 1: 'An object', 2: 'An object type', 3: 'A linked reference', 4: 'A reference alias',
               5: 'Interrupt data', 6: 'Itself'}
# (object types by number, after xEdit's list; the ones the game's packages use read right by their names: Sit 10
# furniture, UseWeapon 11/18/19 weapons, Eat 15 food + 27 chairs, Sleep 26 beds, Shout 28)
PACK_OBJECT_TYPES = {0: 'None', 1: 'Activators', 2: 'Armour', 3: 'Books', 4: 'Containers', 5: 'Doors', 6: 'Ingredients',
                     7: 'Lights', 8: 'Miscellaneous', 9: 'Flora', 10: 'Furniture', 11: 'Weapons: any', 12: 'Ammo',
                     13: 'Keys', 14: 'Alchemy', 15: 'Food', 16: 'Combat wearable', 17: 'Wearable', 18: 'Weapons: ranged',
                     19: 'Weapons: melee', 20: 'Weapons: none', 21: 'Magic: any', 22: 'Magic: aimed', 23: 'Magic: touch',
                     24: 'Magic: self', 25: 'Actors', 26: 'Beds', 27: 'Chairs', 28: 'Shouts'}
PACK_BRANCH_FLAGS = {1: 'Repeats when complete'}
PACK_PROC_FLAGS = {1: 'Success completes the package'}


def _pack_data(fields):
    """A package's data values: ([[ANAM, its value field if any]], [UNAM index bytes], (start, end) of the run from
    after PKCU to XNAM). None without PKCU."""
    tags = [t for t, _b in fields]
    if 'PKCU' not in tags:
        return None
    a = tags.index('PKCU') + 1
    vals, n = [], a
    while n < len(fields) and fields[n][0] == 'ANAM':
        one = [fields[n]]
        n += 1
        if n < len(fields) and fields[n][0] not in ('ANAM', 'UNAM', 'XNAM'):
            one.append(fields[n])
            n += 1
        vals.append(one)
    idx = []
    while n < len(fields) and fields[n][0] == 'UNAM':
        idx.append(fields[n][1])
        n += 1
    return vals, idx, (a, n)


def _pack_tree(fields):
    """A package's procedure tree: ([[fields of one branch]] in pre-order, [(index, name, flags)] its data inputs'
    names, (start, end) of the branches, (start, end) of the names). Both empty after XNAM when it has none."""
    tags = [t for t, _b in fields]
    if 'XNAM' not in tags:
        return [], [], (len(fields),) * 2, (len(fields),) * 2
    n = b0 = tags.index('XNAM') + 1
    branches = []
    while n < len(fields) and fields[n][0] == 'ANAM':
        one = [fields[n]]
        n += 1
        while n < len(fields) and fields[n][0] in PACK_TREE_TAGS and fields[n][0] != 'ANAM':
            one.append(fields[n])
            n += 1
        branches.append(one)
    b1 = n
    names = []
    while n + 2 < len(fields) and fields[n][0] == 'UNAM' and fields[n + 1][0] == 'BNAM' and fields[n + 2][0] == 'PNAM':
        names.append((fields[n][1][0] if fields[n][1] else 0, tes4z(fields[n + 1][1]),
                      struct.unpack('<I', fields[n + 2][1][:4].ljust(4, b'\0'))[0]))
        n += 3
    return branches, names, (b0, b1), (b1, n)


def tes4z(b):
    return b.split(b'\0', 1)[0].decode('cp1252', 'replace')


def _pk_form(v, key_of, name_of):
    return [key_of(v), name_of(v)] if v else ''


def _pkdata_decode(one, n, index, key_of, name_of):
    """One data value: {_n, index, type, value | how/form/num/radius|count | topic/subtype}."""
    typ = tes4z(one[0][1])
    row = {'_n': n, 'index': index, 'type': typ}
    if len(one) < 2:
        return row
    tag, b = one[1]
    if tag == 'CNAM':
        if typ == 'Bool' and len(b) == 1:
            row['value'] = bool(b[0])
        elif typ == 'Int' and len(b) == 4:
            row['value'] = struct.unpack('<i', b)[0]
        elif len(b) == 4:
            row['value'] = struct.unpack('<f', b)[0]
    elif tag in ('PLDT', 'PTDA') and len(b) == 12:
        how, v, extra = struct.unpack('<iIi', b)
        row['how'] = how
        if how in TYPED_FIDS[tag.lower()]:
            row['form'] = _pk_form(v, key_of, name_of)
        else:
            row['num'] = struct.unpack('<i', b[4:8])[0]
        row['radius' if tag == 'PLDT' else 'count'] = extra
    elif tag == 'PDTO' and len(b) == 8:
        k, v = struct.unpack('<II', b)
        if k == 0:
            row['topic'] = _pk_form(v, key_of, name_of)
        else:
            row['subtype'] = b[4:8].decode('latin-1')
    elif tag == 'TPIC' and len(b) == 4:
        row['topic'] = _pk_form(struct.unpack('<I', b)[0], key_of, name_of)
    return row


def _pkdata_encode(row, old, fid_of):
    """One data value's fields back: the one it came from (_n) with the row's values laid in."""
    n = row.get('_n')
    if not (isinstance(n, int) and 0 <= n < len(old)):
        raise ValueError('A package\'s data inputs come from its procedure: they can\'t be added here.')
    one = [list(f) for f in old[n]]
    if len(one) < 2:
        return [tuple(f) for f in one]
    key = lambda v: (v[0] if isinstance(v, list) else v) or ''
    tag, b = one[1]
    if tag == 'CNAM' and 'value' in row:
        typ = tes4z(one[0][1])
        if typ == 'Bool' and len(b) == 1:
            if bool(b[0]) != bool(row['value']):    # (164 of the game's say yes with a byte other than 1: kept)
                b = bytes([1 if row['value'] else 0])
        elif typ == 'Int' and len(b) == 4:
            b = struct.pack('<i', int(row['value']))
        elif len(b) == 4:
            b = struct.pack('<f', float(row['value']))
    elif tag in ('PLDT', 'PTDA') and len(b) == 12:
        d = bytearray(b)
        how = int(row.get('how', struct.unpack_from('<i', d)[0]))
        struct.pack_into('<i', d, 0, how)
        if how in TYPED_FIDS[tag.lower()]:
            if 'form' in row:
                struct.pack_into('<I', d, 4, fid_of(key(row['form'])) if key(row['form']) else 0)
        elif 'num' in row:
            struct.pack_into('<i', d, 4, int(row['num'] or 0))
        x = 'radius' if tag == 'PLDT' else 'count'
        if x in row:
            struct.pack_into('<i', d, 8, int(row[x]))
        b = bytes(d)
    elif tag == 'PDTO' and len(b) == 8:
        if struct.unpack_from('<I', b)[0] == 0 and 'topic' in row:
            b = b[:4] + struct.pack('<I', fid_of(key(row['topic'])) if key(row['topic']) else 0)
        elif 'subtype' in row:
            b = b[:4] + str(row['subtype']).encode('latin-1')[:4].ljust(4, b'\0')
    elif tag == 'TPIC' and len(b) == 4 and 'topic' in row:
        b = struct.pack('<I', fid_of(key(row['topic'])) if key(row['topic']) else 0)
    one[1] = [tag, b]
    return [tuple(f) for f in one]


def _pktree_decode(branches, key_of, name_of):
    """The tree as flat rows in pre-order: {_n, depth, type, conds, flags (a composite's PRCB) | proc, pflags,
    inputs (PKC2), overrides}."""
    rows, stack = [], []                    # (stack: children still to come under each open composite)
    for n, br in enumerate(branches):
        while stack and stack[-1] == 0:
            stack.pop()
        depth = len(stack)
        if stack:
            stack[-1] -= 1
        row = {'_n': n, 'depth': depth, 'type': tes4z(br[0][1]),
               'conds': [cond_decode(b, x, j, key_of, name_of) for j, (b, x) in enumerate(_cond_groups(br))]}
        prcb = next((b for t, b in br if t == 'PRCB'), None)
        if prcb is not None and len(prcb) == 8:
            kids, row['flags'] = struct.unpack('<II', prcb)
            row['children'] = kids
            stack.append(kids)
        else:
            row['proc'] = next((tes4z(b) for t, b in br if t == 'PNAM'), '')
            row['pflags'] = next((struct.unpack('<I', b)[0] for t, b in br if t == 'FNAM' and len(b) == 4), 0)
            row['inputs'] = [b[0] for t, b in br if t == 'PKC2' and b]
            row['overrides'] = sum(1 for t, _b in br if t in ('PFO2', 'PFOR'))
        rows.append(row)
    return rows


def _pktree_encode(rows, old, fid_of):
    """The branches back from flat rows in pre-order (depth): each from the branch it came from (_n), or a copy of
    one (_copy); a composite's PRCB child count made from the rows under it, CITC from its conditions."""
    out = []
    if not rows:
        return out
    depths = [int(r.get('depth', 0)) for r in rows]
    if depths[0] != 0 or depths.count(0) != 1:
        raise ValueError('A procedure tree has one branch at its top.')
    for k, r in enumerate(rows):
        n = r.get('_n', r.get('_copy'))
        if not (isinstance(n, int) and 0 <= n < len(old)):
            raise ValueError('A new branch starts as a copy of one already in the tree.')
        base = old[n]
        typ = str(r.get('type') or tes4z(base[0][1]))
        composite = any(t == 'PRCB' for t, _b in base)
        if composite != (typ in PACK_COMPOSITES):
            raise ValueError('A procedure can\'t become a %s here (or the other way round).' % typ)
        kids = 0
        for j in range(k + 1, len(rows)):
            if depths[j] <= depths[k]:
                break
            if depths[j] == depths[k] + 1:
                kids += 1
        if k + 1 < len(rows) and depths[k + 1] > depths[k] + 1:
            raise ValueError('A branch can only go one step under the one before it.')
        if composite and not kids:
            raise ValueError('A %s needs at least one branch under it.' % typ)
        if not composite and kids:
            raise ValueError('Only a Sequence, Stacked, Simultaneous or Random branch has branches under it.')
        conds = conds_encode(r['conds'], base, fid_of) if 'conds' in r else [f for f in base if f[0] in COND_TAGS]
        ncond = sum(1 for t, _b in conds if t == 'CTDA')
        head = [('ANAM', typ.encode('cp1252') + b'\0'), ('CITC', struct.pack('<I', ncond))] + conds
        rest = []
        for t, b in base:
            if t in ('ANAM', 'CITC') + COND_TAGS:
                continue
            if t == 'PRCB':
                fl = int(r['flags']) if 'flags' in r else struct.unpack_from('<I', b, 4)[0]
                b = struct.pack('<II', kids, fl)
            elif t == 'FNAM' and 'pflags' in r:
                b = struct.pack('<I', int(r['pflags']))
            rest.append((t, b))
        out += head + rest
    return out


def pack_outline(rows, values, names):
    """Each branch in words, as the tree reads: 'Sequence', 'Travel: Destination = near Whiterun' (rows: the tree's
    rows; values: {index: a value's words}; names: {index: name}). Returns [text a row]."""
    out = []
    for r in rows:
        if 'proc' not in r:
            out.append(r['type'])
            continue
        bits = []
        for i in r.get('inputs', []):
            if i == 0xFF:
                continue
            nm, v = names.get(i, ''), values.get(i)
            if v not in (None, ''):
                bits.append('%s: %s' % (nm, v) if nm else v)
        out.append(r['proc'] + (' (%s)' % '; '.join(bits) if bits else ''))
    return out
SHOW['SCEN'] = [('FNAM', [('flags', '<I', 0, 'Flags', 'flags', {0x1: 'Begins when the quest starts', 0x2: 'Stops when the quest stops',
                                                       0x8: 'Repeats while its conditions hold', 0x10: 'Can be interrupted'})]),
                ('HNAM', 'Scene', 'scene')]
# Story Manager nodes: a node's place in the tree is its parent (PNAM) and the sibling before it (SNAM, none = first)
SM_EVENTS = {'ADCR': 'Crime gold', 'ADIA': 'Actor dialogue', 'AFAV': 'Player activates actor', 'AHEL': 'Actor hello',
             'AIPL': 'Player adds item', 'ARRT': 'Arrest', 'ASSU': 'Assault actor', 'BRIB': 'Bribe',
             'CAST': 'Cast magic', 'CHRR': 'Change relationship rank', 'CLOC': 'Change location', 'CLRL': 'Clear location',
             'CRFT': 'Craft item', 'DEAD': 'Dead body', 'ESJA': 'Escape jail', 'FLAT': 'Flatter', 'INTM': 'Intimidate',
             'JAIL': 'Jail', 'KILL': 'Kill actor', 'LEVL': 'Increase level', 'LOCK': 'Lock pick',
             'NVPE': 'New voice power', 'PFIN': 'Pay fine', 'PRFV': 'Player receives favour', 'REMP': 'Player removes item',
             'SCPT': 'Script event', 'SKIL': 'Skill increase', 'STIJ': 'Served time', 'TRES': 'Trespass'}
SM_EVENT_CODES = {struct.unpack('<I', c.encode('ascii'))[0]: '%s (%s)' % (n, c) for c, n in SM_EVENTS.items()}
# (a quest's own header fields, measured over the game's 2,384 quests: ENAM = the Story Manager event that starts it
# (ADIA 906, SCPT 278, CLOC 186…), QTGL = one global a field (88 quests: the journal's text display globals), FLTR =
# the Object Window folder; its conditions come in two runs round NEXT, which every quest has: before it the
# dialogue conditions (every line of the quest needs them), after it the event conditions (Story Manager))
SHOW['QUST'][1:1] = [('ENAM', [('event', '<I', 0, 'Event', 'enum', {0: 'None', **SM_EVENT_CODES})]),
                     ('QTGL', 'Text display globals', 'fids'), ('FLTR', 'Object Window folder', 'str'),
                     ('CTDA', 'Dialogue conditions', 'qconds'), ('NEXT', 'Event conditions', 'qconds')]
SM_NODE_FLAGS = {0x1: 'Random', 0x2: 'Warn if no child quest starts'}
SM_QUEST_FLAGS = {0x1: 'Do all before repeating', 0x2: 'Shares event', 0x4: 'Runs only some'}
SM_NODE = [('PNAM', 'Parent', 'fid'), ('SNAM', 'After (sibling)', 'fid'), ('CTDA', 'Only when', 'conds')]
SHOW['SMBN'] = [('DNAM', [('flags', '<I', 0, 'Flags', 'flags', SM_NODE_FLAGS)])] + SM_NODE
SHOW['SMQN'] = [('DNAM', [('flags', '<H', 0, 'Flags', 'flags', SM_NODE_FLAGS),
                          ('qflags', '<H', 2, 'Quest flags', 'flags', SM_QUEST_FLAGS)]),
                ('XNAM', [('max', '<I', 0, 'Most at once', 'int')]),
                ('MNAM', [('run', '<I', 0, 'Quests to run', 'int')]),
                ('NNAM', 'Quests', 'smquests')] + SM_NODE
SHOW['SMEN'] = [('ENAM', [('event', '<I', 0, 'Event', 'enum', SM_EVENT_CODES)]),
                ('DNAM', [('flags', '<I', 0, 'Flags', 'flags', SM_NODE_FLAGS)])] + SM_NODE
SM_QUEST_TAGS = ('QNAM', 'NNAM', 'FNAM', 'RNAM')
# (form fields every record of the type has, 0 = none: cleared, they stay as 0)
KEEP_ZERO = {(t, f) for t in ('SMBN', 'SMQN', 'SMEN') for f in ('PNAM', 'SNAM')} | {('WTHR', 'MNAM'), ('WTHR', 'NNAM'), ('REGN', 'WNAM'),
                                                                                    ('TACT', 'VNAM'), ('LTEX', 'MNAM'), ('LSCR', 'NNAM'), ('FSTP', 'DATA')}


def _sm_quests(fields):
    """A quest node's quests [{quest fid, flags (FNAM) or None, hours (RNAM) or None}] and where the run lies (QNAM
    the count, then each NNAM with its FNAM / RNAM: the game's 540 all have it so, last in the record)."""
    start = next((n for n, (t, _b) in enumerate(fields) if t in SM_QUEST_TAGS), None)
    if start is None:
        return [], (len(fields), len(fields))
    out, n = [], start
    while n < len(fields) and fields[n][0] in SM_QUEST_TAGS:
        t, b = fields[n]
        if t == 'NNAM' and len(b) == 4:
            out.append({'quest': struct.unpack('<I', b)[0], 'flags': None, 'hours': None})
        elif t == 'FNAM' and out and len(b) == 4:
            out[-1]['flags'] = struct.unpack('<I', b)[0]
        elif t == 'RNAM' and out and len(b) == 4:
            out[-1]['hours'] = struct.unpack('<f', b)[0]
        n += 1
    return out, (start, n)


def _sm_quests_encode(rows, fid_of):
    key = lambda v: (v[0] if isinstance(v, list) else v) or ''
    rows = [r for r in rows if key(r.get('quest'))]
    out = [('QNAM', struct.pack('<I', len(rows)))]
    for r in rows:
        out.append(('NNAM', struct.pack('<I', fid_of(key(r['quest'])))))
        if r.get('flags'):
            out.append(('FNAM', struct.pack('<I', int(r['flags']))))
        if r.get('hours'):                  # (none of the game's says 0: no RNAM)
            out.append(('RNAM', struct.pack('<f', float(r['hours']))))
    return out


# ---------- world data and sound ----------
# Kinds: a member 'color' ('3s': red, green, blue bytes; '#rrggbb' on the page); 'colors' (a table of byte colours,
# each 4 bytes with the fourth kept: 'grid' = one field, row by row, a column a time of day; 'copies' = the field
# repeats, one copy a column); 'entries' (one field of fixed-size entries; a row's _n keeps the bytes no column shows)
TIMES = ('Sunrise', 'Day', 'Sunset', 'Night')
TIME_COLS = ('Dawn', 'Day', 'Dusk', 'Night')     # (a colour table's column heads: short enough for a 300px dock)
SKY_COLOURS = ('Upper sky', 'Near fog', 'Unknown', 'Ambient', 'Sunlight', 'Sun', 'Stars', 'Lower sky', 'Horizon',
               'Effects', 'Far clouds', 'Far cloud shade', 'Far fog', 'Sky statics', 'Water',
               'Sun glare', 'Moon glare')
AMBIENT = ('From +X', 'From -X', 'From +Y', 'From -Y', 'From above', 'From below', 'Specular')
SHOW['WTHR'] = [
    ('MNAM', 'Precipitation', 'fid'), ('NNAM', 'Visual effect', 'fid'),
    ('DATA', [('flags', '<B', 11, 'Kind', 'flags', {0x1: 'Pleasant', 0x2: 'Cloudy', 0x4: 'Rainy', 0x8: 'Snowy',
                                                   0x10: 'Sky statics always seen', 0x20: 'Sky statics follow the sun'}),
              ('wind', '<B', 0, 'Wind speed', 'int'), ('winddir', '<B', 17, 'Wind direction', 'int'),
              ('windrange', '<B', 18, 'Wind spread', 'int'), ('trans', '<B', 3, 'Change speed', 'int'),
              ('glare', '<B', 4, 'Sun glare', 'int'), ('sundamage', '<B', 5, 'Sun damage', 'int'),
              ('precipin', '<B', 6, 'Rain fades in', 'int'), ('precipout', '<B', 7, 'Rain fades out', 'int'),
              ('thunderin', '<B', 8, 'Thunder fades in', 'int'), ('thunderout', '<B', 9, 'Thunder fades out', 'int'),
              ('thunderfreq', '<B', 10, 'Thunder often', 'int'), ('lightning', '3s', 12, 'Lightning colour', 'color'),
              ('vfxin', '<B', 15, 'Effect begins', 'int'), ('vfxout', '<B', 16, 'Effect ends', 'int')]),
    ('FNAM', [('daynear', '<f', 0, 'Fog near (day)', 'float'), ('dayfar', '<f', 4, 'Fog far (day)', 'float'),
              ('nightnear', '<f', 8, 'Fog near (night)', 'float'), ('nightfar', '<f', 12, 'Fog far (night)', 'float'),
              ('daypower', '<f', 16, 'Fog power (day)', 'float'), ('nightpower', '<f', 20, 'Fog power (night)', 'float'),
              ('daymax', '<f', 24, 'Fog most (day)', 'float'), ('nightmax', '<f', 28, 'Fog most (night)', 'float')]),
    ('IMSP', [(t.lower(), '<I', 4 * k, 'Image space (%s)' % t.lower(), 'fid') for k, t in enumerate(TIMES)]),
    ('HNAM', [(t.lower(), '<I', 4 * k, 'God rays (%s)' % t.lower(), 'fid') for k, t in enumerate(TIMES)]),
    ('NAM0', 'Colours', 'colors', SKY_COLOURS, TIME_COLS, 'grid'),
    ('DALC', 'Ambient light', 'colors', AMBIENT, TIME_COLS, 'copies'),
    ('SNAM', 'Sounds', 'list', [('sound', '<I', 0, 'Sound', 'fid'), ('type', '<I', 4, 'Type (0 default 1 rain 2 wind 3 thunder)', 'int')]),
    ('TNAM', 'Sky statics', 'fids'), ('MODL', 'Aurora model', 'str'),
] + [(t, 'Cloud layer %d' % k, 'str') for k, t in enumerate(CLOUD_TAGS)]
SHOW['CLMT'] = [
    ('WLST', 'Weathers', 'entries', 12, [('weather', '<I', 0, 'Weather', 'fid'), ('chance', '<i', 4, 'Chance (%)', 'int')]),
    ('TNAM', [('sunrise0', '<B', 0, 'Dawn from (×10m)', 'int'), ('sunrise1', '<B', 1, 'Dawn to (×10m)', 'int'),
              ('sunset0', '<B', 2, 'Dusk from (×10m)', 'int'), ('sunset1', '<B', 3, 'Dusk to (×10m)', 'int'),
              ('volatility', '<B', 4, 'Volatility', 'int'), ('moons', '<B', 5, 'Moons', 'flags', {0x40: 'Masser', 0x80: 'Secunda'})]),
    ('FNAM', 'Sun texture', 'str'), ('GNAM', 'Sun glare texture', 'str'), ('MODL', 'Sky model', 'str'),
]
SHOW['IMGS'] = [
    ('HNAM', [('adaptspeed', '<f', 0, 'Eye adapt speed', 'float'), ('adaptstrength', '<f', 32, 'Eye adapt strength', 'float'),
              ('blur', '<f', 4, 'Bloom blur radius', 'float'), ('threshold', '<f', 8, 'Bloom threshold', 'float'),
              ('bloom', '<f', 12, 'Bloom scale', 'float'), ('receive', '<f', 16, 'Takes bloom at', 'float'),
              ('white', '<f', 20, 'White', 'float'), ('sunlight', '<f', 24, 'Sunlight scale', 'float'),
              ('sky', '<f', 28, 'Sky scale', 'float')]),
    ('CNAM', [('saturation', '<f', 0, 'Saturation', 'float'), ('brightness', '<f', 4, 'Brightness', 'float'),
              ('contrast', '<f', 8, 'Contrast', 'float')]),
    ('TNAM', [('amount', '<f', 0, 'Tint amount', 'float'), ('r', '<f', 4, 'Tint red (0-1)', 'float'),
              ('g', '<f', 8, 'Tint green (0-1)', 'float'), ('b', '<f', 12, 'Tint blue (0-1)', 'float')]),
    ('DNAM', [('strength', '<f', 0, 'Focus blur', 'float'), ('distance', '<f', 4, 'Focus distance', 'float'),
              ('range', '<f', 8, 'Focus range', 'float')]),
]
SHOW['LGTM'] = [
    ('DATA', [('ambient', '3s', 0, 'Ambient colour', 'color'), ('directional', '3s', 4, 'Directional colour', 'color'),
              ('fade', '<f', 28, 'Directional fade', 'float'), ('rotxy', '<i', 20, 'Light turn (XY)', 'int'),
              ('rotz', '<i', 24, 'Light turn (Z)', 'int'), ('fognearc', '3s', 8, 'Fog colour (near)', 'color'),
              ('fogfarc', '3s', 72, 'Fog colour (far)', 'color'), ('fognear', '<f', 12, 'Fog near', 'float'),
              ('fogfar', '<f', 16, 'Fog far', 'float'), ('fogpower', '<f', 36, 'Fog power', 'float'),
              ('fogmax', '<f', 76, 'Fog most', 'float'), ('fogclip', '<f', 32, 'Fog clip distance', 'float'),
              ('fadebegin', '<f', 80, 'Light fade begins', 'float'), ('fadeend', '<f', 84, 'Light fade ends', 'float')]),
    ('DALC', 'Ambient light', 'colors', AMBIENT, ('Colour',), 'copies'),
]
SHOW['REGN'] = [
    ('RCLR', [('colour', '3s', 0, 'Map colour', 'color')]), ('WNAM', 'Worldspace', 'fid'),
    ('RDWT', 'Weathers', 'entries', 12, [('weather', '<I', 0, 'Weather', 'fid'), ('chance', '<i', 4, 'Chance (%)', 'int')]),
    ('RDMO', 'Music', 'fid'),
    ('RDSA', 'Sounds', 'entries', 12, [('sound', '<I', 0, 'Sound', 'fid'),
                                       ('when', '<I', 4, 'When (1 fair 2 cloudy 4 rain 8 snow)', 'int'),
                                       ('chance', '<f', 8, 'Chance', 'float')]),
    ('RDMP', 'Map name', 'lstring'),
    # (what the Region Editor scatters: objects (52 bytes an entry, after xEdit's layout) and grass; the game's own
    # 70 object and 1 grass sections are all empty, so the meaning of the numbers is the CK's, not measured)
    ('RDOT', 'Objects', 'entries', 52, [('object', '<I', 0, 'Object', 'fid'), ('density', '<f', 8, 'Density (a cell)', 'float'),
                                        ('cluster', '<B', 12, 'Clustering', 'int'), ('minslope', '<B', 13, 'Slope from', 'int'),
                                        ('maxslope', '<B', 14, 'Slope to', 'int'),
                                        ('flags', '<B', 15, 'Flags (1 conform, 4 size ±, 8/16/32 turn ±, 64 tree, 128 huge rock)', 'int'),
                                        ('radius', '<H', 18, 'Cluster radius', 'int'), ('minz', '<f', 20, 'Height from', 'float'),
                                        ('maxz', '<f', 24, 'Height to', 'float'), ('sink', '<f', 28, 'Sink', 'float'),
                                        ('sinkvar', '<f', 32, 'Sink ±', 'float'), ('sizevar', '<f', 36, 'Size ± (%)', 'float'),
                                        ('turnx', '<H', 40, 'Turn ± X', 'int'), ('turny', '<H', 42, 'Turn ± Y', 'int'),
                                        ('turnz', '<H', 44, 'Turn ± Z', 'int')]),
    ('RDGS', 'Grass', 'entries', 8, [('grass', '<I', 0, 'Grass', 'fid')]),
]
REGN_SECTION = {'RDWT': 3, 'RDMP': 4, 'RDMO': 7, 'RDSA': 7, 'RDOT': 2, 'RDGS': 6}    # (the section a field belongs in: RDAT's type)


def regn_areas(fields):
    """A region's areas: [{'edge': RPLI's edge fall-off, 'points': [[x, y]...]}], each an RPLI then its RPLD (x, y f32
    pairs). A border region (record flag 0x40) keeps the player inside them: BorderRegionSkyrim is one of 173 points."""
    out = []
    for t, b in fields:
        if t == 'RPLI':
            out.append({'edge': struct.unpack_from('<I', b)[0] if len(b) >= 4 else 0, 'points': []})
        elif t == 'RPLD':
            if not out:
                out.append({'edge': 0, 'points': []})
            out[-1]['points'] = [list(struct.unpack_from('<2f', b, o)) for o in range(0, len(b) - 7, 8)]
    return out


def regn_set_areas(fields, areas):
    """fields with every RPLI/RPLD replaced by areas (as regn_areas gives them), where the first stood (else after
    WNAM, where the game's regions keep them)."""
    at = next((n for n, (t, _b) in enumerate(fields) if t in ('RPLI', 'RPLD')), None)
    rest = [(t, b) for t, b in fields if t not in ('RPLI', 'RPLD')]
    if at is None:
        at = next((n + 1 for n, (t, _b) in enumerate(rest) if t == 'WNAM'), len(rest))
    else:
        at = sum(1 for t, _b in fields[:at] if t not in ('RPLI', 'RPLD'))
    new = []
    for a in areas:
        pts = a.get('points') or []
        if len(pts) < 3:
            raise ValueError('A region area needs three points or more.')
        new.append(('RPLI', struct.pack('<I', int(a.get('edge') or 0))))
        new.append(('RPLD', b''.join(struct.pack('<2f', float(x), float(y)) for x, y in pts)))
    return rest[:at] + new + rest[at:]
SHOW['WATR'] = [
    NAME, ('ANAM', [('opacity', '<B', 0, 'Opacity', 'int')]),
    ('FNAM', [('flags', '<B', 0, 'Flags', 'flags', {1: 'Causes damage', 8: 'Enable flowmap', 16: 'Blend normals'})]),
    ('DATA', [('damage', '<H', 0, 'Damage per second', 'int')]),
    ('DNAM', [('shallow', '3s', 40, 'Shallow colour', 'color'), ('deep', '3s', 44, 'Deep colour', 'color'),
              ('reflection', '3s', 48, 'Reflection colour', 'color'), ('reflectivity', '<f', 20, 'Reflectivity', 'float'),
              ('reflmag', '<f', 196, 'Reflection ×', 'float'), ('fresnel', '<f', 24, 'Fresnel', 'float'),
              ('refraction', '<f', 152, 'Refraction', 'float'), ('sunspec', '<f', 16, 'Sun specular power', 'float'),
              ('fognear', '<f', 32, 'Fog near (above)', 'float'), ('fogfar', '<f', 36, 'Fog far (above)', 'float'),
              ('fogamount', '<f', 132, 'Fog amount (above)', 'float'), ('ufognear', '<f', 144, 'Fog near (under)', 'float'),
              ('ufogfar', '<f', 148, 'Fog far (under)', 'float'), ('ufogamount', '<f', 140, 'Fog amount (under)', 'float'),
              ('flowscale', '<f', 228, 'Flowmap scale', 'float')]),
    ('NAM5', 'Flow normals texture', 'str'),
    ('SNAM', 'Open sound', 'fid'), ('INAM', 'Image space', 'fid'), ('TNAM', 'Material', 'fid'),
]
SHOW['MUSC'] = [
    ('FNAM', [('flags', '<I', 0, 'Flags', 'flags', {0x1: 'Plays one selection', 0x2: 'Abrupt change', 0x4: 'Cycles tracks',
                                                    0x8: 'Keeps track order', 0x20: 'Ducks the current track',
                                                    0x40: 'Doesn\'t queue'})]),
    ('PNAM', [('priority', '<H', 0, 'Priority', 'int'), ('ducking', '<H', 2, 'Ducking (dB×100)', 'int')]),
    ('WNAM', [('fade', '<f', 0, 'Fade (s)', 'float')]), ('TNAM', 'Tracks', 'fids'),
]
SHOW['ASPC'] = [('SNAM', 'Ambient sound', 'fid'), ('RDAT', 'Region sound', 'fid'), ('BNAM', 'Reverb', 'fid')]
SHOW['IDLE'] = [
    ('DNAM', 'Animation file', 'str'), ('ENAM', 'Animation event', 'str'),
    ('ANAM', [('parent', '<I', 0, 'Parent', 'fid'), ('previous', '<I', 4, 'Previous', 'fid')]),
    ('DATA', [('flags', '<B', 2, 'Flags', 'flags', {1: 'Parent', 2: 'Sequence', 4: 'No attacking', 8: 'Blocking'}),
              ('min', '<B', 0, 'Loops at least', 'int'), ('max', '<B', 1, 'Loops at most', 'int'),
              ('group', '<B', 3, 'Group section', 'int'), ('delay', '<H', 4, 'Replay delay', 'int')]),
    ('CTDA', 'Only when', 'conds'),
]
# (the type codes are hashes of the engine's class names: one per kind)
SOUND_TYPES = {0x1EEF540A: 'Standard', 0x54651A43: 'Compound', 0xED157AE3: 'Auto weapon'}
TRACK_TYPES = {0x6ED7E048: 'Single track', 0x23F678C3: 'Palette', 0xA1A9C4D5: 'Silent track'}
SHOW['SNDR'] = [
    ('CNAM', [('type', '<I', 0, 'Type', 'enum', SOUND_TYPES)]),
    ('GNAM', 'Category', 'fid'), ('ANAM', 'Sound files (one a line: picked at random)', 'strs'),
    ('ONAM', 'Output model', 'fid'),
    ('LNAM', [('looping', '<B', 1, 'Looping', 'enum', {0: 'None', 0x08: 'Loop', 0x10: 'Envelope fast', 0x20: 'Envelope slow'}),
              ('rumble', '<B', 3, 'Rumble', 'int')]),
    ('BNAM', [('freqshift', '<b', 0, 'Frequency shift (%)', 'int'), ('freqvar', '<b', 1, 'Frequency variance (%)', 'int'),
              ('priority', '<B', 2, 'Priority', 'int'), ('dbvar', '<B', 3, 'Volume variance (dB)', 'int'),
              ('atten', '<H', 4, 'Static attenuation (dB×100)', 'int')]),
    ('SNAM', 'Alternate for', 'fid'), ('CTDA', 'Only when', 'conds'),
]
SHOW['MUST'] = [
    ('CNAM', [('type', '<I', 0, 'Type', 'enum', TRACK_TYPES)]),
    ('ANAM', 'Track file', 'str'), ('BNAM', 'Finale file', 'str'),
    ('FLTV', [('duration', '<f', 0, 'Duration (s)', 'float')]), ('DNAM', [('fadeout', '<f', 0, 'Fade-out (s)', 'float')]),
    ('FNAM', 'Cue points (s)', 'floats'),
    ('LNAM', [('loopbegin', '<f', 0, 'Loop begins (s)', 'float'), ('loopend', '<f', 4, 'Loop ends (s)', 'float'),
              ('loops', '<I', 8, 'Loops', 'int')]),
    ('SNAM', 'Tracks (palette)', 'fids'), ('CTDA', 'Only when', 'conds'),
]
SHOW['SOPM'] = [
    ('NAM1', [('flags', '<B', 0, 'Flags', 'flags', {0x1: 'Fades with distance', 0x2: 'Allows rumble'}),
              ('reverb', '<B', 3, 'Reverb send (%)', 'int')]),
    ('MNAM', [('type', '<I', 0, 'Output', 'enum', {0: 'Positioned (HRTF)', 1: 'Set speakers'})]),
    ('ANAM', [('mindist', '<f', 4, 'Full volume within', 'float'), ('maxdist', '<f', 8, 'Silent beyond', 'float')] +
             [('curve%d' % k, '<B', 12 + k, 'Fade curve %d' % (k + 1), 'int') for k in range(5)]),
]
SHOW['SNCT'] = [
    NAME, ('PNAM', 'Parent', 'fid'),
    ('FNAM', [('flags', '<I', 0, 'Flags', 'flags', {0x1: 'Muted under water', 0x2: 'In the audio menu'})]),
    ('VNAM', [('volume', '<H', 0, 'Volume (0-65535)', 'int')]), ('UNAM', [('menu', '<H', 0, 'Menu volume (0-65535)', 'int')]),
]


def _float_text(v):
    """A float32 as the shortest text that reads back to the same float32."""
    for p in range(6, 10):
        s = '%.*g' % (p, v)
        if struct.pack('<f', float(s)) == struct.pack('<f', v):
            return s
    return repr(v)


# ---------- game settings, relationships, actor values and skill trees (GMST RELA AVIF) ----------
FIDS.update({
    # (a game setting: its value's kind is its editor ID's first letter; only s-settings hold text, localized)
    'GMST': {'EDID': 'gmstedid', 'DATA': 'gmstdata'},
    'RELA': dict(_COMMON, DATA=(0, 4, 12)),
    'AVIF': dict(_COMMON, ANAM=None, CNAM=None, AVSK=None, PNAM=AT0, FNAM=None, XNAM=None, YNAM=None, HNAM=None,
                 VNAM=None, SNAM=AT0, INAM=None),
})
ORDER.update({
    'GMST': 'EDID DATA'.split(),
    'RELA': 'EDID DATA'.split(),
    'AVIF': 'EDID FULL DESC ANAM CNAM AVSK PNAM'.split(),     # (then the skill tree's nodes, to the end)
})
GMST_KINDS = {'s': 'text', 'f': 'float', 'i': 'int', 'b': 'bool', 'u': 'int'}
RELA_RANKS = {0: 'Lover', 1: 'Ally', 2: 'Confidant', 3: 'Friend', 4: 'Acquaintance', 5: 'Rival', 6: 'Foe', 7: 'Enemy',
              8: 'Archnemesis'}
SHOW['GMST'] = [('DATA', 'Value', 'gmst')]
SHOW['RELA'] = [('DATA', [('parent', '<I', 0, 'Parent', 'fid'), ('child', '<I', 4, 'Child', 'fid'),
                          ('rank', '<H', 8, 'Rank', 'enum', RELA_RANKS), ('assoc', '<I', 12, 'Association', 'fid'),
                          ('flags', '<B', 11, 'Flags', 'flags', {0x80: 'Secret'})])]
SHOW['AVIF'] = [
    NAME, ('DESC', 'Description', 'lstring'), ('ANAM', 'Abbreviation', 'str'),
    ('AVSK', [('usemult', '<f', 0, 'Skill use \u00d7', 'float'), ('useoffset', '<f', 4, 'Skill use +', 'float'),
              ('improvemult', '<f', 8, 'Level up \u00d7', 'float'),
              ('improveoffset', '<f', 12, 'Level up +', 'float')]),
    ('PNAM', 'Skill tree', 'perktree'),
]
NODE_TAGS = ('PNAM', 'FNAM', 'XNAM', 'YNAM', 'HNAM', 'VNAM', 'SNAM', 'CNAM', 'INAM')
NODE_FMT = {'FNAM': ('flags', '<I'), 'XNAM': ('x', '<i'), 'YNAM': ('y', '<i'), 'HNAM': ('h', '<f'), 'VNAM': ('v', '<f'),
            'INAM': ('id', '<I')}


def gmst_kind(fields):
    """A game setting's kind (text, float, int, bool) by its editor ID's first letter, as the game reads it."""
    e = next((b for t, b in fields if t == 'EDID'), b'')
    return GMST_KINDS.get(e[:1].decode('ascii', 'replace').lower(), 'int')


def _tree_nodes(fields):
    """(where the skill tree starts: its first PNAM, [[fields of one node: PNAM .. INAM]]). A node is PNAM (the
    perk), FNAM, XNAM/YNAM (grid place), HNAM/VNAM (offsets), SNAM (the skill), CNAM (the nodes it leads to, by
    INAM), INAM (its own ID): the game's are all in that order."""
    start = next((n for n, (t, _b) in enumerate(fields) if t == 'PNAM'), len(fields))
    nodes = []
    for t, b in fields[start:]:
        if t == 'PNAM' or not nodes:
            nodes.append([])
        nodes[-1].append((t, b))
    return start, nodes


def _node_decode(node, n, key_of, name_of):
    fid = lambda v: [key_of(v), name_of(v)] if v else ['', '']
    row = {'_n': n, 'links': []}
    for t, b in node:
        if t in ('PNAM', 'SNAM') and len(b) == 4:
            row['perk' if t == 'PNAM' else 'skill'] = fid(struct.unpack('<I', b)[0])
        elif t == 'CNAM' and len(b) == 4:
            row['links'].append(struct.unpack('<I', b)[0])
        elif t in NODE_FMT and len(b) == 4:
            name, fmt = NODE_FMT[t]
            row[name] = struct.unpack(fmt, b)[0]
    return row


def _node_encode(row, old, fid_of):
    """One node back: the one it came from (_n) with its values laid in (a field it lacked stays lacking), or a new
    one in the game's order."""
    n = row.get('_n')
    fresh = [(t, bytes(4)) for t in NODE_TAGS if t != 'CNAM']
    base = list(old[n]) if isinstance(n, int) and 0 <= n < len(old) else fresh
    k = lambda v: v[0] if isinstance(v, list) else v
    out = []
    for t, b in base:
        if t == 'CNAM':
            continue
        if t in ('PNAM', 'SNAM'):
            v = k(row.get('perk' if t == 'PNAM' else 'skill'))
            b = struct.pack('<I', fid_of(v) if v else 0)
        elif t in NODE_FMT and NODE_FMT[t][0] in row:
            name, fmt = NODE_FMT[t]
            b = struct.pack(fmt, float(row[name]) if fmt == '<f' else int(row[name]))
        out.append((t, b))
    links = [('CNAM', struct.pack('<I', int(x))) for x in row.get('links', [])]
    at = next((j for j, (t, _b) in enumerate(base) if t == 'CNAM'), None)
    if at is not None:                      # (where its links stood)
        at = sum(1 for t, _b in base[:at] if t != 'CNAM')
    else:
        at = next((j for j, (t, _b) in enumerate(out) if t == 'INAM'), len(out))
    return out[:at] + links + out[at:]


def _hex(b):
    return '#%02x%02x%02x' % tuple(b[:3])


def _unhex(v):
    v = str(v).lstrip('#')
    return bytes.fromhex(v[:6].ljust(6, '0'))


def _colors_decode(spec, fields):
    """A colour table: (row names, column names, [[hex] a row]) for the rows and columns the record's bytes hold."""
    tag, _l, _k, rows, cols, how = spec
    got = [b for t, b in fields if t == tag]
    if not got:
        return None
    if how == 'grid':
        b = got[0]
        n = min(len(rows), len(b) // (4 * len(cols)))
        return rows[:n], cols, [[_hex(b[(r * len(cols) + c) * 4:]) for c in range(len(cols))] for r in range(n)]
    got = got[:len(cols)]
    n = min(len(rows), min(len(b) for b in got) // 4)
    return rows[:n], cols[:len(got)], [[_hex(b[r * 4:]) for b in got] for r in range(n)]


def _colors_apply(spec, fields, value):
    tag, _l, _k, _rows, cols, how = spec
    at = [n for n, (t, _b) in enumerate(fields) if t == tag]
    if not at:
        return
    if how == 'grid':
        b = bytearray(fields[at[0]][1])
        for r, row in enumerate(value):
            for c, v in enumerate(row[:len(cols)]):
                o = (r * len(cols) + c) * 4
                if o + 3 <= len(b):
                    b[o:o + 3] = _unhex(v)
        fields[at[0]] = (tag, bytes(b))
        return
    for c, n in enumerate(at[:len(cols)]):
        b = bytearray(fields[n][1])
        for r, row in enumerate(value):
            if c < len(row) and r * 4 + 3 <= len(b):
                b[r * 4:r * 4 + 3] = _unhex(row[c])
        fields[n] = (tag, bytes(b))


def _entries_decode(spec, fields, key_of, name_of):
    tag, _l, _k, size, members = spec
    b = next((b for t, b in fields if t == tag), b'')
    rows = []
    for k in range(len(b) // size):
        row = {'_n': k}
        for name, fmt, off, _lab, mk in members:
            v = struct.unpack_from(fmt, b, k * size + off)[0]
            row[name] = ([key_of(v), name_of(v)] if v else ['', '']) if mk == 'fid' else v
        rows.append(row)
    return rows


def _entries_encode(spec, old, rows, fid_of):
    """The field's bytes: each row from the entry it came from (_n), so what no column shows stays."""
    _t, _l, _k, size, members = spec
    out = []
    for row in rows:
        n = row.get('_n')
        b = bytearray(old[n * size:(n + 1) * size] if isinstance(n, int) and 0 <= n and (n + 1) * size <= len(old) else bytes(size))
        for name, fmt, off, _lab, mk in members:
            v = row.get(name, 0)
            if mk == 'fid':
                v = v[0] if isinstance(v, list) else v
                v = fid_of(v) if v else 0
            struct.pack_into(fmt, b, off, float(v) if mk == 'float' else int(v))
        out.append(bytes(b))
    return b''.join(out)


def _regn_insert(fields, tag, b):
    """A region field that wasn't there goes into its section (RDAT of its type), the section made at the end if the
    region has none; music before sounds, as the game's have them."""
    typ = REGN_SECTION[tag]
    for n, (t, x) in enumerate(fields):
        if t == 'RDAT' and len(x) >= 4 and struct.unpack_from('<I', x)[0] == typ:
            m = n + 1
            while m < len(fields) and fields[m][0] != 'RDAT' and not (tag == 'RDMO' and fields[m][0] == 'RDSA'):
                m += 1
            fields.insert(m, (tag, b))
            return
    fields += [('RDAT', struct.pack('<IBBxx', typ, 0, 50)), (tag, b)]


# ---------- the second batch ----------
def _floats(spec):
    """[(name, offset, label)] -> members, all floats."""
    return [(n, '<f', o, lab, 'float') for n, o, lab in spec]


COLOUR = lambda tag, label='Colour': (tag, [('color', '3s', 0, label, 'color')])
SHOW['LSCR'] = [
    ('DESC', 'Loading text', 'lstring'), ('NNAM', 'Model (static)', 'fid'),
    ('SNAM', [('scale', '<f', 0, 'Scale', 'float')]),
    ('RNAM', [('x', '<h', 0, 'Turn X', 'int'), ('y', '<h', 2, 'Turn Y', 'int'), ('z', '<h', 4, 'Turn Z', 'int')]),
    ('ONAM', [('min', '<h', 0, 'Turns from', 'int'), ('max', '<h', 2, 'Turns to', 'int')]),
    ('XNAM', _floats([('x', 0, 'Offset X'), ('y', 4, 'Offset Y'), ('z', 8, 'Offset Z')])),
    ('MOD2', 'Camera path', 'str'), ('CTDA', 'Only when', 'conds'),
]
SHOW['CSTY'] = [
    ('CSGD', _floats([('offense', 0, 'Offensive ×'), ('defense', 4, 'Defensive ×'), ('group', 8, 'Group offensive ×'),
                      ('melee', 12, 'Melee ×'), ('magic', 16, 'Magic ×'), ('ranged', 20, 'Ranged ×'),
                      ('shout', 24, 'Shout ×'), ('unarmed', 28, 'Unarmed ×'), ('staff', 32, 'Staff ×'),
                      ('avoid', 36, 'Avoids threats (chance)')])),
    ('CSME', _floats([('staggered', 0, 'Attacks the staggered ×'), ('pstaggered', 4, 'Power attacks the staggered ×'),
                      ('pblocking', 8, 'Power attacks a blocker ×'), ('bash', 12, 'Bash ×'), ('recoil', 16, 'Bash recoil ×'),
                      ('bashattack', 20, 'Bash attack ×'), ('bashpower', 24, 'Bash power attack ×'),
                      ('special', 28, 'Special attack ×')])),
    ('CSCR', _floats([('circle', 0, 'Circling ×'), ('fallback', 4, 'Falling back ×'), ('flank', 8, 'Flank distance'),
                      ('stalk', 12, 'Stalk time')])),
    ('CSLR', _floats([('strafe', 0, 'Strafing ×')])),
    ('CSFL', _floats([('hover', 0, 'Hover chance'), ('dive', 4, 'Dive bomb chance'), ('ground', 8, 'Ground attack chance'),
                      ('hovertime', 12, 'Hover time'), ('groundtime', 16, 'Ground attack time'),
                      ('perch', 20, 'Perch attack chance'), ('perchtime', 24, 'Perch attack time'),
                      ('flying', 28, 'Flying attack chance')])),
    ('DATA', [('flags', '<I', 0, 'Flags', 'flags', {1: 'Dueling', 2: 'Flanking', 4: 'Dual wields'})]),
]
SHOW['VTYP'] = [('DNAM', [('flags', '<B', 0, 'Flags', 'flags', {1: 'Default dialogue allowed', 2: 'Female'})])]
SHOW['CLFM'] = [NAME, COLOUR('CNAM'), ('FNAM', [('flags', '<I', 0, 'Flags', 'flags', {1: 'Playable'})])]
SHOW['LTEX'] = [
    ('TNAM', 'Texture set', 'fid'), ('MNAM', 'Material', 'fid'),
    ('HNAM', [('friction', '<B', 0, 'Friction', 'int'), ('bounce', '<B', 1, 'Bounce', 'int')]),
    ('SNAM', [('specular', '<B', 0, 'Specular exponent', 'int')]),
    ('INAM', [('flags', '<I', 0, 'Flags', 'flags', {1: 'Snow'})]), ('GNAM', 'Grasses', 'fids'),
]
SHOW['GRAS'] = [
    ('DATA', [('density', '<B', 0, 'Density', 'int'), ('minslope', '<B', 1, 'Least slope', 'int'),
              ('maxslope', '<B', 2, 'Most slope', 'int'), ('water', '<H', 4, 'Distance from water', 'int'),
              ('waterrule', '<I', 8, 'Water rule', 'enum', {0: 'Above, at least', 1: 'Above, at most', 2: 'Below, at least',
                                                          3: 'Below, at most', 4: 'Either, at least', 5: 'Either, at most',
                                                          6: 'Either, at most above', 7: 'Either, at most below'}),
              ('posrange', '<f', 12, 'Position range', 'float'), ('heightrange', '<f', 16, 'Height range', 'float'),
              ('colorrange', '<f', 20, 'Colour range', 'float'), ('wave', '<f', 24, 'Wave period', 'float'),
              ('flags', '<B', 28, 'Flags', 'flags', {1: 'Vertex lighting', 2: 'Uniform scaling', 4: 'Fits to slope'})]),
    ('MODL', 'Model', 'str'),
]
SHOW['ARTO'] = [('MODL', 'Model', 'str'),
                ('DNAM', [('type', '<I', 0, 'Type', 'enum', {0: 'Magic casting', 1: 'Magic hit effect', 2: 'Enchantment effect'})])]
# (an effect shader: fill / texture, edge, then particles; blend modes, frames and what the game hasn't named left out)
SHOW['EFSH'] = [
    ('ICON', 'Fill texture', 'str'), ('ICO2', 'Particle texture', 'str'), ('NAM7', 'Holes texture', 'str'),
    ('NAM8', 'Membrane palette', 'str'), ('NAM9', 'Particle palette', 'str'),
    ('DATA', [('fillcolor', '3s', 16, 'Fill colour', 'color')] +
     _floats([('fillin', 20, 'Fill fades in (s)'), ('fillfull', 24, 'Fill full (s)'), ('fillout', 28, 'Fill fades out (s)'),
              ('fillalpha', 84, 'Fill alpha'), ('fillpersist', 32, 'Fill lasting alpha'),
              ('fillpulse', 36, 'Fill pulse size'), ('fillfreq', 40, 'Fill pulse frequency'),
              ('fillu', 44, 'Fill scrolls (U)'), ('fillv', 48, 'Fill scrolls (V)'), ('falloff', 52, 'Edge falloff')]) +
     [('edgecolor', '3s', 56, 'Edge colour', 'color')] +
     _floats([('edgein', 60, 'Edge fades in (s)'), ('edgefull', 64, 'Edge full (s)'), ('edgeout', 68, 'Edge fades out (s)'),
              ('edgealpha', 88, 'Edge alpha'), ('edgepersist', 72, 'Edge lasting alpha'),
              ('edgepulse', 76, 'Edge pulse size'), ('edgefreq', 80, 'Edge pulse frequency'),
              ('birthup', 112, 'Particles ramp up (s)'), ('birthfull', 116, 'Particles full (s)'),
              ('birthdown', 120, 'Particles ramp down (s)'), ('birthratio', 124, 'Particle birth ratio'),
              ('persist', 128, 'Lasting particles'), ('life', 132, 'Particle life (s)'), ('lifevar', 136, 'Particle life ±'),
              ('speed', 140, 'Particle speed'), ('accel', 144, 'Particle acceleration'),
              ('scale1', 172, 'Particle scale (start)'), ('scale2', 176, 'Particle scale (end)')]) +
     [('pcolor1', '3s', 188, 'Particle colour 1', 'color'), ('pcolor2', '3s', 192, 'Particle colour 2', 'color'),
      ('pcolor3', '3s', 196, 'Particle colour 3', 'color')] +
     _floats([('palpha1', 200, 'Particle alpha 1'), ('palpha2', 204, 'Particle alpha 2'), ('palpha3', 208, 'Particle alpha 3'),
              ('ptime1', 212, 'Colour 1 at (0-1)'), ('ptime2', 216, 'Colour 2 at (0-1)'), ('ptime3', 220, 'Colour 3 at (0-1)')]) +
     [('addon', '<I', 244, 'Addon models (debris)', 'fid'), ('sound', '<I', 308, 'Ambient sound', 'fid'),
      ('flags', '<I', 384, 'Flags', 'flags', {0x1: 'No membrane shader', 0x8: 'No particle shader', 0x10: 'Edge inverse',
                                              0x20: 'Skin only', 0x200: 'Lit', 0x8000: 'Animated particles'})]),
]
# (an image space modifier: its length, then keyed curves (time, value); the curves' key counts live in DNAM, kept in
# step by apply (IMAD_COUNT). Curves 08–10 and 14 aren't named anywhere and stay as they are.)
KEYS = [('time', '<f', 0, 'Time', 'float'), ('value', '<f', 4, 'Value', 'float')]
KEYS_RGBA = [('time', '<f', 0, 'Time', 'float'), ('r', '<f', 4, 'Red', 'float'), ('g', '<f', 8, 'Green', 'float'),
             ('b', '<f', 12, 'Blue', 'float'), ('a', '<f', 16, 'Amount', 'float')]
IMAD_LOOK = {0x11: 'Saturation', 0x12: 'Brightness', 0x13: 'Contrast'}
IMAD_HDR = {0: 'Eye adapt speed', 1: 'Bloom blur', 2: 'Bloom threshold', 3: 'Bloom scale', 4: 'Target brightness (least)',
            5: 'Target brightness (most)', 6: 'Sunlight', 7: 'Sky'}
# (what a modifier is mostly for first: tint, fade, saturation / brightness / contrast, blurs; the HDR curves last)
SHOW['IMAD'] = [
    ('DNAM', [('flags', '<I', 0, 'Flags', 'flags', {1: 'Animatable'}), ('duration', '<f', 4, 'Lasts (s)', 'float')]),
    ('TNAM', 'Tint', 'entries', 20, KEYS_RGBA), ('NAM3', 'Fade colour', 'entries', 20, KEYS_RGBA),
] + [(t, n + s, 'entries', 8, KEYS) for k, n in IMAD_LOOK.items() for t, s in ((IMAD_MULT[k], ' ×'), (IMAD_ADD[k], ' +'))] + [
    (t, n, 'entries', 8, KEYS) for t, n in (('BNAM', 'Blur'), ('VNAM', 'Double vision'), ('RNAM', 'Radial blur'),
                                             ('SNAM', 'Radial blur ramp up'), ('UNAM', 'Radial blur start'),
                                             ('NAM1', 'Radial blur ramp down'), ('NAM2', 'Radial blur down start'),
                                             ('WNAM', 'Depth of field'), ('XNAM', 'Focus distance'),
                                             ('YNAM', 'Focus range'), ('NAM4', 'Motion blur'))] + \
    [(t, n + s, 'entries', 8, KEYS) for k, n in IMAD_HDR.items() for t, s in ((IMAD_MULT[k], ' ×'), (IMAD_ADD[k], ' +'))]
# (where DNAM keeps each curve's key count: found record by record over the game's 311)
IMAD_COUNT = dict([(IMAD_MULT[k], 8 + 8 * k) for k in range(21)] + [(IMAD_ADD[k], 12 + 8 * k) for k in range(21)] +
                  [('TNAM', 176), ('BNAM', 180), ('VNAM', 184), ('RNAM', 188), ('SNAM', 192), ('UNAM', 196),
                   ('WNAM', 212), ('XNAM', 216), ('YNAM', 220), ('NAM1', 228), ('NAM2', 232), ('NAM3', 236),
                   ('NAM4', 240)])
SHOW['LCRT'] = [COLOUR('CNAM')]
SHOW['AACT'] = [COLOUR('CNAM')]
SHOW['EYES'] = [NAME, ('ICON', 'Texture', 'str'),
                ('DATA', [('flags', '<B', 0, 'Flags', 'flags', {1: 'Playable', 2: 'Not male', 4: 'Not female'})])]
SHOW['TACT'] = [NAME, ('MODL', 'Model', 'str'), ('VNAM', 'Voice type', 'fid'), ('SNAM', 'Looping sound', 'fid'),
                ('KWDA', 'Keywords', 'fids')]
SHOW['IDLM'] = [('IDLF', [('flags', '<B', 0, 'Flags', 'flags', {1: 'Runs in order', 4: 'Once', 0x10: 'Sandbox ignores it'})]),
                ('IDLT', [('timer', '<f', 0, 'Idle timer (s)', 'float')]), ('IDLA', 'Animations', 'fids')]
SHOW['DUAL'] = [('DATA', [('projectile', '<I', 0, 'Projectile', 'fid'), ('explosion', '<I', 4, 'Explosion', 'fid'),
                          ('shader', '<I', 8, 'Effect shader', 'fid'), ('art', '<I', 12, 'Hit effect art', 'fid'),
                          ('impact', '<I', 16, 'Impact data set', 'fid'),
                          ('scale', '<I', 20, 'Inherits scale', 'flags', {1: 'Hit effect art', 2: 'Projectile', 4: 'Explosion'})])]
SHOW['MOVT'] = [('MNAM', 'Name', 'str'),
                ('SPED', _floats([('lwalk', 0, 'Left, walk'), ('lrun', 4, 'Left, run'), ('rwalk', 8, 'Right, walk'),
                                  ('rrun', 12, 'Right, run'), ('fwalk', 16, 'Forward, walk'), ('frun', 20, 'Forward, run'),
                                  ('bwalk', 24, 'Back, walk'), ('brun', 28, 'Back, run'),
                                  ('turnwalk', 32, 'Turn in place, walk'), ('turnrun', 36, 'Turn in place, run'),
                                  ('turnmove', 40, 'Turn while moving')])),
                ('INAM', _floats([('direction', 0, 'Changes at (direction)'), ('speed', 4, 'Changes at (speed)'),
                                  ('turn', 8, 'Changes at (turn speed)')]))]
SHOW['ADDN'] = [('MODL', 'Model', 'str'), ('DATA', [('index', '<i', 0, 'Node index', 'int')]),
                ('DNAM', [('cap', '<H', 0, 'Most particle systems', 'int')]), ('SNAM', 'Sound', 'fid')]
SHOW['ANIO'] = [('MODL', 'Model', 'str'), ('BNAM', 'Unload event', 'str')]
SHOW['MATO'] = [('MODL', 'Model', 'str'),
                ('DATA', _floats([('falloff', 0, 'Falloff scale'), ('bias', 4, 'Falloff bias'), ('noise', 8, 'Noise UV scale'),
                                  ('uv', 12, 'Material UV scale'), ('px', 16, 'Projection X'), ('py', 20, 'Projection Y'),
                                  ('pz', 24, 'Projection Z'), ('damp', 28, 'Normal dampener'), ('r', 32, 'Single pass red (0-1)'),
                                  ('g', 36, 'Single pass green (0-1)'), ('b', 40, 'Single pass blue (0-1)')]) +
                 [('flags', '<I', 44, 'Flags', 'flags', {1: 'Single pass'})])]
SHOW['VOLI'] = [(t, [('v', '<f', 0, lab, 'float')]) for t, lab in zip(VOLI_TAGS, (
    'Intensity', 'Own colour share', 'Red (0-1)', 'Green (0-1)', 'Blue (0-1)', 'Density share', 'Density size',
    'Density wind speed', 'Density falling speed', 'Phase share', 'Phase scattering', 'Sampling range'))]
SHOW['ASTP'] = [('MPRT', 'Male parent', 'str'), ('FPRT', 'Female parent', 'str'), ('MCHT', 'Male child', 'str'),
                ('FCHT', 'Female child', 'str'), ('DATA', [('flags', '<I', 0, 'Flags', 'flags', {1: 'Family'})])]
SHOW['SPGD'] = [('DATA', _floats([('gravity', 0, 'Falling speed'), ('turn', 4, 'Turning speed'), ('sizex', 8, 'Particle width'),
                                  ('sizey', 12, 'Particle height'), ('cmin', 16, 'Centre offset (least)'),
                                  ('cmax', 20, 'Centre offset (most)'), ('rot', 24, 'Starting turn range')]) +
                 [('subx', '<I', 28, 'Subtextures across', 'int'), ('suby', '<I', 32, 'Subtextures down', 'int'),
                  ('type', '<I', 36, 'Type', 'enum', {0: 'Rain', 1: 'Snow'}), ('box', '<I', 40, 'Box size', 'int'),
                  ('density', '<f', 44, 'Particle density', 'float')]),
                ('ICON', 'Particle texture', 'str')]
SHOW['COLL'] = [('DESC', 'Description', 'lstring'), ('MNAM', 'Name', 'str'), COLOUR('FNAM', 'Debug colour'),
                ('GNAM', [('flags', '<I', 0, 'Flags', 'flags', {1: 'Trigger volume', 2: 'Sensor', 4: 'Navmesh obstacle'})]),
                ('CNAM', 'Collides with', 'fids')]
SHOW['FSTP'] = [('DATA', 'Impact data set', 'fid'), ('ANAM', 'Tag', 'str')]
SHOW['IPCT'] = [
    ('MODL', 'Model', 'str'),
    ('DATA', [('lasts', '<f', 0, 'Effect lasts (s)', 'float'),
              ('orient', '<I', 4, 'Faces', 'enum', {0: 'Surface normal', 1: 'Projectile vector', 2: 'Projectile reflection'}),
              ('angle', '<f', 8, 'Angle threshold', 'float'), ('radius', '<f', 12, 'Placement radius', 'float'),
              ('sound', '<I', 16, 'Sound level', 'enum', {0: 'Loud', 1: 'Normal', 2: 'Silent', 3: 'Very loud'}),
              ('flags', '<B', 20, 'Flags', 'flags', {1: 'No decal data'}),
              ('result', '<B', 21, 'Result', 'enum', {0: 'Default', 1: 'Destroy', 2: 'Bounce', 3: 'Impale', 4: 'Stick'})]),
    ('DODT', _floats([('minw', 0, 'Decal width (least)'), ('maxw', 4, 'Decal width (most)'), ('minh', 8, 'Decal height (least)'),
                      ('maxh', 12, 'Decal height (most)'), ('depth', 16, 'Decal depth'), ('shine', 20, 'Decal shininess'),
                      ('parallax', 24, 'Parallax scale')]) + [('color', '3s', 32, 'Decal colour', 'color')]),
    ('DNAM', 'Texture set', 'fid'), ('ENAM', 'Second texture set', 'fid'), ('SNAM', 'Sound', 'fid'),
    ('NAM1', 'Second sound', 'fid'), ('NAM2', 'Hazard', 'fid'),
]
SHOW['IPDS'] = [('PNAM', 'Impacts', 'list', [('material', '<I', 0, 'Material', 'fid'), ('impact', '<I', 4, 'Impact', 'fid')])]
CAM_AT = {0: 'Attacker', 1: 'Projectile', 2: 'Target', 3: 'Lead actor'}
SHOW['CAMS'] = [
    ('MODL', 'Model', 'str'),
    ('DATA', [('action', '<I', 0, 'Action', 'enum', {0: 'Shoot', 1: 'Fly', 2: 'Hit', 3: 'Zoom'}),
              ('location', '<I', 4, 'From', 'enum', CAM_AT), ('target', '<I', 8, 'Looking at', 'enum', CAM_AT),
              ('flags', '<I', 12, 'Flags', 'flags', {1: 'Follows its location', 2: 'Turns with its target',
                                                    4: 'Doesn\'t follow the bone', 8: 'First person', 0x10: 'No tracer',
                                                    0x20: 'Starts at time zero'})] +
     _floats([('player', 16, 'Player time ×'), ('targettime', 20, 'Target time ×'), ('global', 24, 'Global time ×'),
              ('max', 28, 'Lasts at most (s)'), ('min', 32, 'Lasts at least (s)'),
              ('between', 36, 'Target % between actors'), ('near', 40, 'Near target distance')])),
    ('MNAM', 'Image space modifier', 'fid'),
]
SHOW['CPTH'] = [('ANAM', [('parent', '<I', 0, 'Parent', 'fid'), ('previous', '<I', 4, 'After (sibling)', 'fid')]),
                ('DATA', [('zoom', '<B', 0, 'Zoom (0 default 1 off 2 shot list; +128 needs shots)', 'int')]),
                ('SNAM', 'Shots', 'fids'), ('CTDA', 'Only when', 'conds')]
SHOW['RFCT'] = [('DATA', [('art', '<I', 0, 'Effect art', 'fid'), ('shader', '<I', 4, 'Effect shader', 'fid'),
                          ('flags', '<I', 8, 'Flags', 'flags', {1: 'Turns to face the target', 2: 'On the camera',
                                                                4: 'Inherits rotation'})])]
SHOW['MATT'] = [('PNAM', 'Parent', 'fid'), ('MNAM', 'Name', 'str'),
                ('CNAM', _floats([('r', 0, 'Havok red (0-1)'), ('g', 4, 'Havok green (0-1)'), ('b', 8, 'Havok blue (0-1)')])),
                ('BNAM', [('buoyancy', '<f', 0, 'Buoyancy', 'float')]),
                ('FNAM', [('flags', '<I', 0, 'Flags', 'flags', {1: 'Stairs', 2: 'Arrows stick'})]), ('HNAM', 'Impact data set', 'fid')]
SHOW['REVB'] = [('DATA', [('decay', '<H', 0, 'Decay (ms)', 'int'), ('hf', '<H', 2, 'High frequency (Hz)', 'int'),
                          ('room', '<b', 4, 'Room filter', 'int'), ('roomhf', '<b', 5, 'Room high filter', 'int'),
                          ('reflections', '<b', 6, 'Reflections', 'int'), ('reverb', '<b', 7, 'Reverb amplitude', 'int'),
                          ('hfratio', '<B', 8, 'Decay high ratio (×100)', 'int'), ('rdelay', '<B', 9, 'Reflection delay', 'int'),
                          ('vdelay', '<B', 10, 'Reverb delay (ms)', 'int'), ('diffusion', '<B', 11, 'Diffusion (%)', 'int'),
                          ('density', '<B', 12, 'Density (%)', 'int')])]
# ---------- the last six: head parts, footstep sets, body part data, debris, default objects, dialogue views ----------
# Measured over every record of these in the game's own plugins (816 HDPT, 60 FSTS, 50 BPTD, 6 DEBR, 6 DOBJ, 1,519
# DLVW). Form IDs value by value (every 4 bytes of every field looked up in the load order, values of 0x800 and up):
# HDPT HNAM (HDPT), TNAM (TXST), CNAM (CLFM), RNAM (FLST); DLVW QNAM (QUST), BNAM (DLBR), TNAM (DIAL); the others as
# the second batch found them. HDPT DATA 0x08 is the extra part flag (all 206 parts another's HNAM names have it),
# 0x10 a solid tint (the orc horns, war paint marks). A head part's files are NAM0 (its kind) + NAM1 (the path)
# pairs, each kind at most once, in kind order (0, 1, 2), as all 1,254 of the game's are.
FIDS.update({
    'HDPT': dict(_COMMON, PNAM=None, HNAM=AT0, NAM0=None, NAM1=None, TNAM=AT0, CNAM=AT0, RNAM=AT0),
    'DLVW': dict(_COMMON, QNAM=AT0, BNAM=AT0, TNAM=AT0, ENAM=None, DNAM=None),
})
BODY_PART_TAGS = ('BPTN', 'BPNN', 'BPNT', 'BPNI', 'BPND', 'NAM1', 'NAM4', 'NAM5')
BODY_PART_TEXT = ('BPNN', 'BPNT', 'BPNI', 'NAM1', 'NAM4')
ORDER.update({
    'HDPT': 'EDID FULL MODL MODT MODS DATA PNAM HNAM NAM0 NAM1 TNAM CNAM RNAM'.split(),
    'DLVW': 'EDID QNAM BNAM TNAM ENAM DNAM'.split(),
    'FSTS': 'EDID XCNT DATA'.split(),
    'BPTD': 'EDID MODL MODT MODS'.split() + list(BODY_PART_TAGS),
    'DEBR': 'EDID DATA MODT'.split(),
    'DOBJ': 'EDID DNAM'.split(),
})
HEAD_PART_TYPES = {0: 'Misc', 1: 'Face', 2: 'Eyes', 3: 'Hair', 4: 'Facial hair', 5: 'Scar', 6: 'Eyebrows'}
HEAD_PART_FLAGS = {0x1: 'Playable', 0x2: 'Male', 0x4: 'Female', 0x8: 'Extra part', 0x10: 'Use solid tint'}
HEAD_FILES = (('race', 0, 'Race morph'), ('tri', 1, 'Tri file'), ('chargen', 2, 'Chargen morph'))


def _head_files(fields):
    """(start, end, {kind: NAM1 bytes or None}) of a head part's NAM0 / NAM1 pairs; start None when it has none."""
    at = [n for n, (t, _b) in enumerate(fields) if t in ('NAM0', 'NAM1')]
    if not at:
        return None, None, {}
    got, kind = {}, None
    for t, b in fields[at[0]:at[-1] + 1]:
        if t == 'NAM0':
            kind = struct.unpack_from('<I', b)[0] if len(b) >= 4 else 0
            got[kind] = None
        elif t == 'NAM1':
            got[kind] = b
    return at[0], at[-1] + 1, got


def _head_files_decode(fields, key_of, name_of, text_of):
    got = _head_files(fields)[2]
    return [{'path': 'NAM1.' + name, 'label': label, 'kind': 'text',
             'value': (got.get(k) or b'').rstrip(b'\0').decode('cp1252', 'replace')} for name, k, label in HEAD_FILES]


def _head_files_apply(fields, path, value, fid_of, text_bytes):
    """One file set or (empty) taken out; the pairs written back in kind order where they stood."""
    k = next((k for name, k, _l in HEAD_FILES if path == 'NAM1.' + name), None)
    if k is None:
        raise ValueError('HDPT %s can\'t be changed here.' % path)
    s, e, got = _head_files(fields)
    if value:
        got[k] = str(value).encode('cp1252', 'replace') + b'\0'
    else:
        got.pop(k, None)
    if s is None:
        s = e = _order_at('HDPT', fields, 'NAM0')
    block = []
    for kind in sorted(got, key=lambda x: (x is None, x or 0)):
        block.append(('NAM0', struct.pack('<I', kind or 0)))
        if got[kind] is not None:
            block.append(('NAM1', got[kind]))
    return fields[:s] + block + fields[e:]


SHOW['HDPT'] = [
    NAME, ('MODL', 'Model', 'str'),
    ('DATA', [('flags', '<B', 0, 'Flags', 'flags', HEAD_PART_FLAGS)]),
    ('PNAM', [('type', '<I', 0, 'Type', 'enum', HEAD_PART_TYPES)]),
    ('HNAM', 'Extra parts', 'fids'),
    ('NAM1', 'Files', 'custom', _head_files_decode, _head_files_apply),
    ('TNAM', 'Texture set', 'fid'), ('CNAM', 'Colour', 'fid'), ('RNAM', 'Valid races', 'fid'),
]

# (a footstep set: XCNT's five counts split DATA's footsteps into the five sets, in this order)
STEP_SETS = (('walk', 'Walking'), ('run', 'Running'), ('walkalt', 'Walking (other)'), ('runalt', 'Running (other)'),
             ('walkalt2', 'Walking (third)'))


def _step_sets(fields):
    f = {t: b for t, b in fields if t in ('XCNT', 'DATA')}
    d = f.get('DATA', b'')
    ids = list(struct.unpack('<%dI' % (len(d) // 4), d[:len(d) // 4 * 4]))
    x = f.get('XCNT', b'')
    counts = struct.unpack_from('<5I', x) if len(x) >= 20 else (len(ids), 0, 0, 0, 0)
    out, p = [], 0
    for n in counts:
        out.append(ids[p:p + n])
        p += n
    out[-1] += ids[p:]                      # (any the counts don't cover: kept, in the last set)
    return out


def _step_sets_decode(fields, key_of, name_of, text_of):
    return [{'path': 'DATA.' + name, 'label': label, 'kind': 'fids', 'value': [[key_of(v), name_of(v)] for v in ids]}
            for (name, label), ids in zip(STEP_SETS, _step_sets(fields))]


def _step_sets_apply(fields, path, value, fid_of, text_bytes):
    k = next((k for k, (name, _l) in enumerate(STEP_SETS) if path == 'DATA.' + name), None)
    if k is None:
        raise ValueError('FSTS %s can\'t be changed here.' % path)
    sets = _step_sets(fields)
    sets[k] = [fid_of(x) for x in value]
    fields = list(fields)
    x = next((b for t, b in fields if t == 'XCNT'), b'')
    new = {'XCNT': struct.pack('<5I', *[len(s) for s in sets]) + (x or b'')[20:],
           'DATA': b''.join(struct.pack('<I', v) for s in sets for v in s)}
    for tag in ('XCNT', 'DATA'):
        at = next((n for n, (t, _b) in enumerate(fields) if t == tag), None)
        if at is None:
            fields.insert(_order_at('FSTS', fields, tag), (tag, new[tag]))
        else:
            fields[at] = (tag, new[tag])
    return fields


SHOW['FSTS'] = [('DATA', 'Footsteps', 'custom', _step_sets_decode, _step_sets_apply)]

# (body part data: after its model, the parts, each BPTN name (some mods' have none: then a part starts at BPNN), BPNN
# node, BPNT VATS target, BPNI IK start node, BPND its data (84 bytes, xEdit's layout; forms measured: debris and
# explosions at 12 16 32 36, zero in the game's, impact data sets at 68 72), NAM1 limb replacement model, NAM4 gore
# target bone, NAM5 texture hashes (empty in the game's, kept)
BODY_PART_FLAGS = {0x1: 'Severable', 0x2: 'IK data', 0x4: 'IK biped data', 0x8: 'Explodable', 0x10: 'IK head',
                   0x20: 'IK head tracking', 0x40: 'Absolute hit chance'}
BODY_PART_TYPES = {0: 'Torso', 1: 'Head', 2: 'Eye', 3: 'Look at', 4: 'Fly grab', 5: 'Saddle'}
BODY_PART = [
    ('BPTN', 'Name', 'lstring'), ('BPNN', 'Node', 'str'), ('BPNT', 'VATS target', 'str'), ('BPNI', 'IK start node', 'str'),
    ('BPND', [('damage', '<f', 0, 'Damage ×', 'float'), ('flags', '<B', 4, 'Flags', 'flags', BODY_PART_FLAGS),
              ('type', '<B', 5, 'Type', 'enum', BODY_PART_TYPES), ('health', '<B', 6, 'Health (%)', 'int'),
              ('av', '<b', 7, 'Actor value', 'int'), ('hit', '<B', 8, 'To-hit chance', 'int'),
              ('xchance', '<B', 9, 'Explosion chance (%)', 'int'), ('xcount', '<H', 10, 'Explodes: debris count', 'int'),
              ('xdebris', '<I', 12, 'Explodes: debris', 'fid'), ('xexplosion', '<I', 16, 'Explodes: explosion', 'fid'),
              ('track', '<f', 20, 'Tracking max angle', 'float'), ('xscale', '<f', 24, 'Explodes: debris scale', 'float'),
              ('scount', '<i', 28, 'Severs: debris count', 'int'), ('sdebris', '<I', 32, 'Severs: debris', 'fid'),
              ('sexplosion', '<I', 36, 'Severs: explosion', 'fid'), ('sscale', '<f', 40, 'Severs: debris scale', 'float'),
              ('gx', '<f', 44, 'Gore offset X', 'float'), ('gy', '<f', 48, 'Gore offset Y', 'float'),
              ('gz', '<f', 52, 'Gore offset Z', 'float'), ('grx', '<f', 56, 'Gore turn X', 'float'),
              ('gry', '<f', 60, 'Gore turn Y', 'float'), ('grz', '<f', 64, 'Gore turn Z', 'float'),
              ('simpact', '<I', 68, 'Severs: impact data', 'fid'), ('ximpact', '<I', 72, 'Explodes: impact data', 'fid'),
              ('sdecals', '<B', 76, 'Severs: decals', 'int'), ('xdecals', '<B', 77, 'Explodes: decals', 'int'),
              ('limbscale', '<f', 80, 'Limb replacement scale', 'float')]),
    ('NAM1', 'Limb replacement model', 'str'), ('NAM4', 'Gore target bone', 'str'),
]


def _body_parts(fields):
    """[(start, end)] of each body part's fields."""
    spans = []
    for n, (t, _b) in enumerate(fields):
        if t == 'BPTN' or (t == 'BPNN' and not (n and fields[n - 1][0] == 'BPTN')):
            spans.append([n, n + 1])
        elif spans and t in BODY_PART_TAGS:
            spans[-1][1] = n + 1
    return spans


def _body_parts_decode(fields, key_of, name_of, text_of):
    out = []
    for n, (s, e) in enumerate(_body_parts(fields)):
        items = decode('BPTD', fields[s:e], name_of, key_of, text_of, show=BODY_PART)
        name = next((x['value'] for x in items if x['path'] == 'BPTN'), '') or 'Part %d' % (n + 1)
        out += [dict(x, path='BPTN.%d.%s' % (n, x['path']), label='%s · %s' % (name, x['label'])) for x in items]
    return out


def _body_parts_apply(fields, path, value, fid_of, text_bytes):
    _top, n, sub = path.split('.', 2)
    spans = _body_parts(fields)
    if not n.isdigit() or int(n) >= len(spans):
        raise ValueError('This body part data has no part %s.' % n)
    s, e = spans[int(n)]
    return fields[:s] + apply('BPTD', fields[s:e], {sub: value}, fid_of, text_bytes, show=BODY_PART,
                              order=list(BODY_PART_TAGS)) + fields[e:]


SHOW['BPTD'] = [('MODL', 'Model', 'str'), ('BPTN', 'Parts', 'custom', _body_parts_decode, _body_parts_apply)]

# (debris: its models, each DATA (chance u8, the model's path, flags u8: 1 has collision) and the model's MODT hashes
# after it (most); the game's DATA end there)
DEBRIS_FLAGS = {1: 'Has collision'}


def _debris(fields):
    """[(index in fields, chance, path bytes, flags, bytes after them)] of each model's DATA."""
    out = []
    for n, (t, b) in enumerate(fields):
        if t == 'DATA' and len(b) >= 2:
            z = b.find(b'\0', 1)
            z = len(b) if z < 0 else z
            out.append((n, b[0], b[1:z], b[z + 1] if z + 1 < len(b) else 0, b[z + 2:]))
    return out


def _debris_decode(fields, key_of, name_of, text_of):
    out = []
    for k, (_n, chance, path, flags, _rest) in enumerate(_debris(fields)):
        m = 'Model %d · ' % (k + 1)
        out += [{'path': 'DATA.%d.chance' % k, 'label': m + 'Chance (%)', 'kind': 'int', 'value': chance},
                {'path': 'DATA.%d.model' % k, 'label': m + 'File', 'kind': 'text', 'value': path.decode('cp1252', 'replace')},
                {'path': 'DATA.%d.flags' % k, 'label': m + 'Flags', 'kind': 'flags', 'value': flags,
                 'choices': [[v, lab] for v, lab in DEBRIS_FLAGS.items()]}]
    return out


def _debris_apply(fields, path, value, fid_of, text_bytes):
    _top, k, what = (path.split('.') + ['', ''])[:3]
    got = _debris(fields)
    if not k.isdigit() or int(k) >= len(got) or what not in ('chance', 'model', 'flags'):
        raise ValueError('DEBR %s can\'t be changed here.' % path)
    n, chance, mpath, flags, rest = got[int(k)]
    if what == 'chance':
        chance = max(0, min(255, int(value)))
    elif what == 'model':
        mpath = str(value).encode('cp1252', 'replace')
    else:
        flags = int(value) & 0xFF
    fields = list(fields)
    fields[n] = ('DATA', bytes([chance]) + mpath + b'\0' + bytes([flags]) + rest)
    return fields


SHOW['DEBR'] = [('DATA', 'Models', 'custom', _debris_decode, _debris_apply)]

# (default objects: DNAM is pairs of a slot's four-letter code and its form; the overrides of Skyrim.esm's pad theirs
# with empty pairs (code 0), kept as they are. Slot names: defaultobjects.py, from the Creation Kit's own table)
import defaultobjects                       # noqa: E402


def _default_objects(b):
    return [(k, b[k:k + 4], struct.unpack_from('<I', b, k + 4)[0]) for k in range(0, len(b) - 7, 8)]


def _default_objects_decode(fields, key_of, name_of, text_of):
    b = next((b for t, b in fields if t == 'DNAM'), b'')
    out = []
    for _k, code, v in _default_objects(b):
        if code == bytes(4):
            continue
        c = code.decode('latin-1')
        out.append({'path': 'DNAM.' + c, 'label': defaultobjects.SLOTS.get(c, c), 'kind': 'fid',
                    'value': key_of(v) if v else '', 'name': name_of(v) if v else '', 'code': c})
    return out


def _default_objects_apply(fields, path, value, fid_of, text_bytes):
    c = path.partition('.')[2]
    if len(c) != 4:
        raise ValueError('DOBJ %s can\'t be changed here.' % path)
    code = c.encode('latin-1')
    fields = list(fields)
    at = next((n for n, (t, _b) in enumerate(fields) if t == 'DNAM'), None)
    b = bytearray(fields[at][1] if at is not None else b'')
    v = fid_of(value) if value else 0
    k = next((k for k, x, _v in _default_objects(bytes(b)) if x == code), None)
    if k is None:
        b += code + struct.pack('<I', v)
    else:
        struct.pack_into('<I', b, k + 4, v)
    if at is None:
        fields.insert(_order_at('DOBJ', fields, 'DNAM'), ('DNAM', bytes(b)))
    else:
        fields[at] = ('DNAM', bytes(b))
    return fields


SHOW['DOBJ'] = [('DNAM', 'Default objects', 'custom', _default_objects_decode, _default_objects_apply)]

# (a dialogue view: the CK's saved layout of a quest's branches and topics (dlview.js draws them); ENAM is 0 but in two
# of Skyrim.esm's (7), its use unknown)
SHOW['DLVW'] = [
    ('QNAM', 'Quest', 'fid'), ('BNAM', 'Branches', 'fids'), ('TNAM', 'Topics', 'fids'),
    ('ENAM', [('kind', '<I', 0, 'Kind', 'int')]), ('DNAM', [('all', '<B', 0, 'Shows all text', 'enum', YES_NO)]),
]
# (an empty text field kept as an empty field, not taken away: the game's effect shaders have them)
KEEP_EMPTY = {('WATR', 'NAM5')} | {('EFSH', t) for t in ('ICON', 'ICO2', 'NAM7', 'NAM8', 'NAM9')} | {('BPTD', t) for t in BODY_PART_TEXT}
# (a list field that keeps its count in another field of the record: (count field, its format))
COUNTED = {('IDLM', 'IDLA'): ('IDLC', '<B'), ('COLL', 'CNAM'): ('INTV', '<I')}


def _keep_counts(rtype, fields, changes):
    """After a change: a list's count field (IDLM IDLC, COLL INTV) and an image space modifier's key counts (DNAM) say
    what the fields now hold. A count field a record lacked is added where it goes."""
    out = list(fields)
    for (t, tag), (ctag, fmt) in COUNTED.items():
        if t != rtype or tag not in changes:
            continue
        b = next((b for x, b in out if x == tag), None)
        if b is None:
            continue
        v = struct.pack(fmt, len(b) // 4)
        at = next((n for n, (x, _b) in enumerate(out) if x == ctag), None)
        if at is not None:
            out[at] = (ctag, v)
        else:
            order = ORDER[rtype]
            before = set(order[:order.index(ctag)])
            out.insert(max([n + 1 for n, (x, _b) in enumerate(out) if x in before] or [0]), (ctag, v))
    if rtype == 'IMAD':
        d = next((n for n, (x, _b) in enumerate(out) if x == 'DNAM'), None)
        if d is not None:
            b = bytearray(out[d][1])
            for tag, off in IMAD_COUNT.items():
                if tag in changes and off + 4 <= len(b):
                    got = next((x for t, x in out if t == tag), b'')
                    struct.pack_into('<I', b, off, len(got) // (20 if tag in ('TNAM', 'NAM3') else 8))
            out[d] = ('DNAM', bytes(b))
    return out


LIST_COUNT ={'LVLO': 'LLCT', 'CNTO': 'COCT', 'KWDA': 'KSIZ', 'PRKR': 'PRKZ', 'SPLO': 'SPCT'}
COED_LISTS = ('LVLO', 'CNTO')      # (lists whose entries may carry a COED (extra data) right after them)
LIST_SIZE = {'LVLO': 12, 'CNTO': 8, 'SNAM': 8, 'PRKR': 8, 'XNAM': 12, ('SHOU', 'SNAM'): 12, ('IPDS', 'PNAM'): 8}   # (by type where it differs)
ONE_EACH = ('SPLO', 'PKID', 'PNAM', 'LNAM', 'MODL', 'TCLT', 'TNAM')
# (struct fields shown even when the record hasn't got them, as zeros, so they can be set: a quest's Event)
SHOW_EMPTY = {('QUST', 'ENAM'): 4}
# (struct members some records stop short of, shown at their default and added only when changed: a water type's
# Flowmap Scale, SE's last DNAM float (31 of Skyrim.esm's 34 have the older 228-byte DNAM); xEdit dev-4.1.6)
MEMBER_DEFAULT = {('WATR', 'DNAM', 'flowscale'): 1.0}
ONE_EACH_IN = {('QUST', 'QTGL'), ('LTEX', 'GNAM'), ('CPTH', 'SNAM'), ('HDPT', 'HNAM'), ('DLVW', 'BNAM'), ('MGEF', 'ESCE')}     # (one form ID a field in these types only)
PACKED = {('EQUP', 'PNAM'), ('MUSC', 'TNAM')}     # (…but packed into one field in these types)     # (fids lists held one form ID a field, not packed into one)


def editable(rtype):
    return rtype in SHOW


def _mods(b, fn):
    """Alternate textures: count u32, then per one a name (u32 length + text), a texture set form ID, an index u32."""
    b = bytearray(b)
    n = struct.unpack_from('<I', b, 0)[0] if len(b) >= 4 else 0
    p = 4
    for _ in range(n):
        ln = struct.unpack_from('<I', b, p)[0]
        p += 4 + ln
        struct.pack_into('<I', b, p, fn(struct.unpack_from('<I', b, p)[0]))
        p += 8
    return bytes(b)


TYPED_FIDS = {'pldt': {0, 1, 4, 6}, 'ptda': {0, 1, 3}}  # (near/in/object/linked-ref keyword; ref/object/keyword)


def _typed_fid(b, fn, spec):
    b = bytearray(b)
    if len(b) >= 8 and struct.unpack_from('<i', b, 0)[0] in TYPED_FIDS[spec]:
        v = struct.unpack_from('<I', b, 4)[0]
        if v:
            struct.pack_into('<I', b, 4, fn(v))
    return bytes(b)


def _ctda(b, fn):
    """A condition: the comparison value is a global's form ID when flag 4 is set; a parameter is a form ID when the
    game's own table says its type holds one (condfuncs), the reference at 24 when it runs on a reference. Without
    the table, the rule of thumb: a value with a top byte is a form (one with 0 needs no re-pointing: the game's own
    file is always the first master)."""
    b = bytearray(b)
    if len(b) < 32:
        return bytes(b)
    pt = condfuncs.params(struct.unpack_from('<H', b, 8)[0])
    if pt is None:
        offs = [o for o in (12, 16, 24) if struct.unpack_from('<I', b, o)[0] >> 24]
    else:
        offs = [o for k, o in ((0, 12), (1, 16)) if k < len(pt) and pt[k] in condfuncs.FORM]
        if struct.unpack_from('<I', b, 20)[0] == RUN_REFERENCE:
            offs.append(24)
    if b[0] & 0x04:
        offs.append(4)
    for o in offs:
        v = struct.unpack_from('<I', b, o)[0]
        if v:
            struct.pack_into('<I', b, o, fn(v))
    return bytes(b)


# ---------- conditions in plain fields ----------
OPS = ['==', '!=', '>', '>=', '<', '<=']
RUN_ON = ['Subject', 'Target', 'Reference', 'Combat target', 'Linked reference', 'Quest alias', 'Package data',
          'Event data']
RUN_REFERENCE = 2
COND_TAGS = ('CTDA', 'CIS1', 'CIS2')


def _cond_groups(fields):
    """[(CTDA bytes, {'CIS1': text bytes, 'CIS2': …})] from a run of condition fields."""
    out = []
    for t, b in fields:
        if t == 'CTDA':
            out.append((b, {}))
        elif t in ('CIS1', 'CIS2') and out:
            out[-1][1][t] = b
    return out


def cond_decode(b, extra, n, key_of, name_of):
    """One condition as the page shows it. A form parameter is [key, name]; a value that isn't a loaded form stays a
    number (written back as it was)."""
    flags, fn = b[0], struct.unpack_from('<H', b, 8)[0]
    pt = condfuncs.params(fn)
    info = condfuncs.functions().get(fn)

    def form(v):
        k = key_of(v) if v else ''
        return [k, name_of(v)] if k else v
    d = {'fn': fn, 'name': info['name'] if info else '#%d' % fn, 'kinds': pt or [], 'op': flags >> 5,
         'or': bool(flags & 1), 'flags': flags & 0x1A, '_n': n,
         'run': struct.unpack_from('<I', b, 20)[0], 'p3': struct.unpack_from('<i', b, 28)[0]}
    v = struct.unpack_from('<I', b, 4)[0]
    if flags & 4:
        d['glob'] = form(v)
    else:
        d['value'] = struct.unpack_from('<f', b, 4)[0]
    for k, o in ((0, 12), (1, 16)):
        v = struct.unpack_from('<I', b, o)[0]
        d['p%d' % (k + 1)] = form(v) if pt and k < len(pt) and pt[k] in condfuncs.FORM else struct.unpack_from('<i', b, o)[0]
    v = struct.unpack_from('<I', b, 24)[0]
    d['ref'] = form(v) if d['run'] == RUN_REFERENCE else v
    for t in ('CIS1', 'CIS2'):
        if t in extra:
            d[t.lower()] = extra[t].rstrip(b'\0').decode('cp1252', 'replace')
    return d


def cond_encode(d, old, fid_of):
    """A condition's fields ([('CTDA', bytes), CIS…]) from the page's shape. Bytes no value covers stay as they were
    (old), so an untouched condition comes back the same."""
    b = bytearray(old) if old and len(old) == 32 else bytearray(32)
    if not (old and len(old) == 32):
        struct.pack_into('<i', b, 28, -1)

    def val(v):
        if isinstance(v, list):
            return fid_of(v[0]) if v and v[0] else 0
        if isinstance(v, str):
            return fid_of(v) if v else 0
        return int(v or 0) & 0xFFFFFFFF
    glob = d.get('glob')
    b[0] = (int(d.get('op', 0)) & 7) << 5 | (int(d.get('flags', 0)) & 0x1A) | (1 if d.get('or') else 0) | \
        (4 if glob is not None else 0)
    if glob is not None:
        struct.pack_into('<I', b, 4, val(glob))
    else:
        struct.pack_into('<f', b, 4, float(d.get('value', 0) or 0))
    struct.pack_into('<H', b, 8, int(d['fn']))
    struct.pack_into('<I', b, 12, val(d.get('p1', 0)))
    struct.pack_into('<I', b, 16, val(d.get('p2', 0)))
    struct.pack_into('<I', b, 20, int(d.get('run', 0)))
    struct.pack_into('<I', b, 24, val(d.get('ref', 0)))
    struct.pack_into('<i', b, 28, int(d.get('p3', -1)))
    out = [('CTDA', bytes(b))]
    for t in ('CIS1', 'CIS2'):
        s = d.get(t.lower())
        if s is not None:
            out.append((t, str(s).encode('cp1252', 'replace') + b'\0'))
    return out


def conds_encode(rows, old_fields, fid_of):
    """A list of conditions (rows from the page, each with _n when it came from old_fields) as fields."""
    old = _cond_groups(old_fields)
    out = []
    for d in rows:
        n = d.get('_n')
        prev = old[n] if isinstance(n, int) and 0 <= n < len(old) else (None, {})
        out += cond_encode(d, prev[0], fid_of)
    return out


# ---------- quests: stages (INDX, then log entries from QSDT) and objectives (QOBJ, its targets from QSTA) ----------
STAGE_TAGS = ('INDX', 'QSDT', 'CTDA', 'CIS1', 'CIS2', 'CNAM', 'NAM0', 'SCHR', 'SCTX', 'SCDA', 'SCRO', 'QNAM')
OBJECTIVE_TAGS = ('QOBJ', 'FNAM', 'NNAM', 'QSTA', 'CTDA', 'CIS1', 'CIS2')


def _quest_blocks(fields, spans=False):
    """A quest's stages [[fields of one stage]] and objectives [[fields of one]], and where each run lies (an empty
    run sits where xEdit's order puts it: stages before objectives, objectives before ANAM)."""
    def run(first, tags, stop_at):
        start = next((n for n, (t, _b) in enumerate(fields) if t == first), None)
        if start is None:
            at = next((n for n, (t, _b) in enumerate(fields) if t in stop_at), len(fields))
            return [], (at, at)
        end, groups = start, []
        while end < len(fields) and fields[end][0] in tags:
            if fields[end][0] == first:
                groups.append([])
            groups[-1].append(fields[end])
            end += 1
        return groups, (start, end)
    stages, ss = run('INDX', STAGE_TAGS, ('QOBJ', 'ANAM', 'ALST', 'ALLS'))
    objectives, os_ = run('QOBJ', OBJECTIVE_TAGS, ('ANAM', 'ALST', 'ALLS'))
    if not objectives and ss[1] > os_[0]:
        os_ = (ss[1], ss[1])
    return (stages, objectives, ss, os_) if spans else (stages, objectives)


def _split(fields, head):
    """[[fields from one `head` to the next]] (what comes before the first head is dropped)."""
    out = []
    for f in fields:
        if f[0] == head:
            out.append([])
        if out:
            out[-1].append(f)
    return out


def _text(tag, fs, text_of):
    b = next((b for t, b in fs if t == tag), None)
    return text_of(tag, b) if b is not None else ''


# ---------- a message's buttons (CK parity, 4 Dec 2026: the Message window's Menu Buttons): each an ITXT text and the
# conditions after it, to the end of the record (the game's 6,000-odd buttons: ITXT then CTDA, nothing else) ----------
def _buttons(fields):
    """[[ITXT and its conditions]] and where the run lies (no buttons: at the end, after TNAM)."""
    start = next((n for n, (t, _b) in enumerate(fields) if t == 'ITXT'), None)
    if start is None:
        return [], (len(fields), len(fields))
    end = start
    while end < len(fields) and fields[end][0] in ('ITXT',) + tuple(COND_TAGS):
        end += 1
    return _split(fields[start:end], 'ITXT'), (start, end)


def _button_decode(bt, n, key_of, name_of, text_of):
    return {'text': _text('ITXT', bt, text_of), '_n': n,
            'conds': [cond_decode(b, x, j, key_of, name_of) for j, (b, x) in enumerate(_cond_groups(bt))]}


def _button_encode(row, old, fid_of, text_bytes):
    n = row.get('_n')
    prev = old[n] if isinstance(n, int) and 0 <= n < len(old) else [('ITXT', b'')]
    out = [('ITXT', text_bytes(str(row.get('text') or '')))] if 'text' in row else [f for f in prev if f[0] == 'ITXT'][:1] or [('ITXT', text_bytes(''))]
    out += conds_encode(row['conds'], prev, fid_of) if 'conds' in row else [f for f in prev if f[0] in COND_TAGS]
    return out


def _stage_decode(st, n, key_of, name_of, text_of):
    index, flags, unk = struct.unpack_from('<HBB', st[0][1]) if len(st[0][1]) >= 4 else (0, 0, 0)
    logs = []
    for k, lg in enumerate(_split(st[1:], 'QSDT')):
        nxt = next((struct.unpack('<I', b)[0] for t, b in lg if t == 'NAM0' and len(b) == 4), 0)
        logs.append({'flags': lg[0][1][0] if lg[0][1] else 0, '_n': k, 'text': _text('CNAM', lg, text_of),
                     'next': [key_of(nxt), name_of(nxt)] if nxt else '',
                     'conds': [cond_decode(b, x, j, key_of, name_of) for j, (b, x) in enumerate(_cond_groups(lg))]})
    return {'index': index, 'flags': flags, 'unk': unk, '_n': n, 'logs': logs}


def _stage_encode(row, old_stages, fid_of, text_bytes):
    n = row.get('_n')
    old = old_stages[n] if isinstance(n, int) and 0 <= n < len(old_stages) else [('INDX', b'')]
    old_logs = _split(old[1:], 'QSDT')
    out = [('INDX', struct.pack('<HBB', int(row['index']), int(row.get('flags', 0)), int(row.get('unk', 0))))]
    for lg in row.get('logs', []):
        k = lg.get('_n')
        prev = old_logs[k] if isinstance(k, int) and 0 <= k < len(old_logs) else [('QSDT', b'\0')]
        out.append(('QSDT', struct.pack('<B', int(lg.get('flags', 0)))))
        out += conds_encode(lg['conds'], prev, fid_of) if 'conds' in lg else [f for f in prev if f[0] in COND_TAGS]
        if 'text' in lg:
            if lg['text']:
                out.append(('CNAM', text_bytes(lg['text'])))
        else:
            out += [f for f in prev if f[0] == 'CNAM']
        nxt = lg.get('next')
        if 'next' in lg:
            if nxt:
                out.append(('NAM0', struct.pack('<I', fid_of(nxt[0] if isinstance(nxt, list) else nxt))))
        else:
            out += [f for f in prev if f[0] == 'NAM0']
        out += [f for f in prev if f[0] in ('SCHR', 'SCDA', 'SCTX', 'QNAM', 'SCRO')]     # (old script data, kept)
    return out


def _objective_decode(ob, n, key_of, name_of, text_of):
    index = struct.unpack_from('<H', ob[0][1])[0] if len(ob[0][1]) >= 2 else 0
    flags = next((struct.unpack('<I', b)[0] for t, b in ob if t == 'FNAM' and len(b) == 4), 0)
    targets = []
    for k, tg in enumerate(_split(ob, 'QSTA')):
        alias, tflags = struct.unpack_from('<iI', tg[0][1]) if len(tg[0][1]) >= 8 else (0, 0)
        targets.append({'alias': alias, 'flags': tflags, '_n': k,
                        'conds': [cond_decode(b, x, j, key_of, name_of) for j, (b, x) in enumerate(_cond_groups(tg))]})
    return {'index': index, 'flags': flags, 'text': _text('NNAM', ob[:next((i for i, f in enumerate(ob) if f[0] == 'QSTA'), len(ob))], text_of),
            '_n': n, 'targets': targets}


def _objective_encode(row, old_objs, fid_of, text_bytes):
    n = row.get('_n')
    old = old_objs[n] if isinstance(n, int) and 0 <= n < len(old_objs) else [('QOBJ', b'')]
    head = old[:next((i for i, f in enumerate(old) if f[0] == 'QSTA'), len(old))]
    old_targets = _split(old, 'QSTA')
    out = [('QOBJ', struct.pack('<H', int(row['index']))), ('FNAM', struct.pack('<I', int(row.get('flags', 0))))]
    if 'text' in row:
        out.append(('NNAM', text_bytes(row['text'] or '')))
    else:
        out += [f for f in head if f[0] == 'NNAM']
    for tg in row.get('targets', []):
        k = tg.get('_n')
        prev = old_targets[k] if isinstance(k, int) and 0 <= k < len(old_targets) else [('QSTA', b'')]
        out.append(('QSTA', struct.pack('<iI', int(tg.get('alias', 0)), int(tg.get('flags', 0)))))
        out += conds_encode(tg['conds'], prev, fid_of) if 'conds' in tg else [f for f in prev if f[0] in COND_TAGS]
    return out


ALIAS_FILLS = (('ALUA', 'unique actor'), ('ALFR', 'forced'), ('ALCO', 'created'), ('ALFL', 'location'),
               ('ALEQ', 'from another quest'), ('ALFE', 'from an event'), ('ALNA', 'near another alias'))


LINE_TAGS = ('TRDT', 'NAM1', 'NAM2', 'NAM3', 'SNAM', 'LNAM')


def _lines(fields):
    """A response's spoken lines [[TRDT and what follows it]] and where they lie (empty: before the conditions)."""
    start = next((n for n, (t, _b) in enumerate(fields) if t == 'TRDT'), None)
    if start is None:
        at = next((n for n, (t, _b) in enumerate(fields) if t in ('CTDA', 'SCHR', 'NEXT', 'RNAM', 'ANAM', 'TWAT', 'ONAM')),
                  len(fields))
        return [], (at, at)
    out, n = [], start
    while n < len(fields) and fields[n][0] in LINE_TAGS:
        if fields[n][0] == 'TRDT':
            out.append([])
        out[-1].append(fields[n])
        n += 1
    return out, (start, n)


def _line_decode(ln, n, key_of, name_of, text_of):
    trdt = ln[0][1] + bytes(24 - len(ln[0][1])) if len(ln[0][1]) < 24 else ln[0][1]
    emo, val, _u, num = struct.unpack_from('<IIiB', trdt)
    sound, flags = struct.unpack_from('<IB', trdt, 16)
    by = {t: b for t, b in ln[1:]}
    z = lambda t: by.get(t, b'').rstrip(b'\0').decode('cp1252', 'replace')
    idle = lambda t: (lambda v: [key_of(v), name_of(v)] if v else '')(struct.unpack('<I', by[t])[0] if len(by.get(t, b'')) == 4 else 0)
    return {'emotion': emo, 'value': val, 'number': num, 'sound': [key_of(sound), name_of(sound)] if sound else '',
            'flags': flags, 'text': text_of('NAM1', by['NAM1']) if 'NAM1' in by else '', 'notes': z('NAM2'),
            'edits': z('NAM3'), 'speaker': idle('SNAM'), 'listener': idle('LNAM'), '_n': n}


def _line_encode(row, old_lines, fid_of, text_bytes):
    n = row.get('_n')
    old = old_lines[n] if isinstance(n, int) and 0 <= n < len(old_lines) else [('TRDT', bytes(24))]
    by = {t: b for t, b in old[1:]}
    trdt = bytearray(old[0][1] if len(old[0][1]) == 24 else bytes(24))
    snd = row.get('sound')
    struct.pack_into('<IIiB', trdt, 0, int(row.get('emotion', 0)), int(row.get('value', 50)),
                     struct.unpack_from('<i', trdt, 8)[0], int(row.get('number', 1)))
    struct.pack_into('<IB', trdt, 16, fid_of(snd[0] if isinstance(snd, list) else snd) if snd else 0, int(row.get('flags', 0)))
    out = [('TRDT', bytes(trdt))]
    out.append(('NAM1', text_bytes(row['text']) if 'text' in row else by.get('NAM1', b'\0')))
    z = lambda k, t: str(row[k]).encode('cp1252', 'replace') + b'\0' if k in row else by.get(t, b'\0')
    out += [('NAM2', z('notes', 'NAM2')), ('NAM3', z('edits', 'NAM3'))]
    # (the speaker's and listener's idles, the CK's Speaker / Listener Idle Anim: an IDLE each, or none)
    for k, t in (('speaker', 'SNAM'), ('listener', 'LNAM')):
        if k in row:
            v = row[k]
            if v:
                out.append((t, struct.pack('<I', fid_of(v[0] if isinstance(v, list) else v))))
        elif t in by:
            out.append((t, by[t]))
    return out


ALIAS_ORDER = ('ALST ALLS ALID FNAM ALFI ALFE ALFD ALUA ALFR ALCO ALCA ALCL ALFA ALRT ALNA ALNT ALEQ ALEA CTDA KNAM ALFL '
               'KSIZ KWDA COCT CNTO SPOR OCOR GWOR ECOR ALDN ALSP ALFC ALPC VTCK ALED').split()
# what an alias is filled with (the fields of each fill; one of them in an alias)
FILLS = {'unique': ('ALUA',), 'forced': ('ALFR',), 'created': ('ALCO', 'ALCA', 'ALCL'), 'location_ref': ('ALFA', 'ALRT', 'KNAM'),
         'near': ('ALNA', 'ALNT'), 'event': ('ALFE', 'ALFD'), 'external': ('ALEQ', 'ALEA'), 'location': ('ALFL',)}
FILL_TAGS = {t for ts in FILLS.values() for t in ts}
ALIAS_FLAGS = {0x1: 'Reserves it', 0x2: 'Optional', 0x4: 'Quest object', 0x8: 'Reuse in the quest', 0x10: 'Allow dead',
               0x20: 'In a loaded area', 0x40: 'Essential', 0x80: 'Allow disabled', 0x100: 'Stores text',
               0x200: 'Allow reserved', 0x400: 'Protected', 0x1000: 'Allow destroyed', 0x2000: 'Closest',
               0x4000: 'Uses stored text', 0x8000: 'Initially disabled', 0x10000: 'Allow cleared',
               0x20000: 'Clear name when removed'}


def _alias_blocks(fields):
    """A quest's aliases [[fields of one, ALST/ALLS to ALED]] and where they lie (after ANAM, else at the end)."""
    start = next((n for n, (t, _b) in enumerate(fields) if t in ('ALST', 'ALLS')), None)
    if start is None:
        at = next((n + 1 for n, (t, _b) in enumerate(fields) if t == 'ANAM'), len(fields))
        return [], (at, at)
    out, n = [], start
    while n < len(fields) and fields[n][0] in ('ALST', 'ALLS'):
        one = []
        while n < len(fields):
            one.append(fields[n])
            n += 1
            if one[-1][0] == 'ALED':
                break
        out.append(one)
    return out, (start, n)


def _alias_decode(a, n, key_of, name_of):
    by = {}
    for t, b in a:
        by.setdefault(t, []).append(b)
    u32 = lambda t, d=0: struct.unpack('<I', by[t][0][:4])[0] if t in by and len(by[t][0]) >= 4 else d
    form = lambda v: [key_of(v), name_of(v)] if v else ''
    fids = lambda t: [form(struct.unpack('<I', b[:4])[0]) for b in by.get(t, []) if len(b) >= 4]
    fill = next((k for k, ts in FILLS.items() if ts[0] in by), 'conditions')
    f = {}
    if fill in ('unique', 'forced', 'location'):
        f['what'] = form(u32(FILLS[fill][0]))
    elif fill == 'created':
        ca = by.get('ALCA', [b'\0\0\0\0'])[0]
        at, how = struct.unpack('<hH', ca[:4]) if len(ca) >= 4 else (0, 0)
        f.update(what=form(u32('ALCO')), at=at, inside=bool(how & 0x8000), level=u32('ALCL'))
    elif fill == 'location_ref':
        f.update(alias=u32('ALFA'), reftype=form(u32('ALRT')), keyword=form(u32('KNAM')))
    elif fill == 'near':
        f.update(alias=u32('ALNA'), type=u32('ALNT'))
    elif fill == 'event':
        f.update(event=by['ALFE'][0][:4].decode('latin-1'), data=by.get('ALFD', [b''])[0][:4].decode('latin-1'))
    elif fill == 'external':
        f.update(quest=form(u32('ALEQ')), alias=u32('ALEA'))
    items = []
    for b in by.get('CNTO', []):
        if len(b) >= 8:
            v, c = struct.unpack('<Ii', b[:8])
            items.append({'item': form(v), 'count': c})
    kw = [x for b in by.get('KWDA', []) for x in struct.unpack('<%dI' % (len(b) // 4), b)]
    conds = [cond_decode(b, x, j, key_of, name_of) for j, (b, x) in enumerate(_cond_groups(a))]
    return {'id': u32(a[0][0]), 'location': a[0][0] == 'ALLS', '_n': n,
            'name': by.get('ALID', [b''])[0].rstrip(b'\0').decode('cp1252', 'replace'), 'flags': u32('FNAM'),
            'fill': fill, 'f': f, 'conds': conds, 'keywords': [form(v) for v in kw], 'items': items,
            'spells': fids('ALSP'), 'factions': fids('ALFC'), 'packages': fids('ALPC'),
            'display': form(u32('ALDN')), 'voice': form(u32('VTCK')),
            # (override package lists, the CK alias window's: spectator, observe corpse, guard warn, combat)
            'spor': form(u32('SPOR')), 'ocor': form(u32('OCOR')), 'gwor': form(u32('GWOR')), 'ecor': form(u32('ECOR'))}


def _alias_encode(row, old_aliases, fid_of):
    """One alias's fields: what the row says, and what it doesn't show kept from the alias it came from (_n), all
    in the game's order."""
    n = row.get('_n')
    old = old_aliases[n] if isinstance(n, int) and 0 <= n < len(old_aliases) else []
    key = lambda v: (v[0] if isinstance(v, list) else v) or ''
    fid = lambda v: struct.pack('<I', fid_of(key(v)) if key(v) else 0)
    groups = {}
    for t, b in old:
        groups.setdefault('CTDA' if t in COND_TAGS else t, []).append((t, b))
    head = 'ALLS' if row.get('location') else 'ALST'
    groups.pop('ALST', None); groups.pop('ALLS', None)
    groups[head] = [(head, struct.pack('<I', int(row['id'])))]
    groups['ALID'] = [('ALID', str(row.get('name', '')).encode('cp1252', 'replace') + b'\0')]
    if 'FNAM' in groups or row.get('flags'):
        groups['FNAM'] = [('FNAM', struct.pack('<I', int(row.get('flags', 0))))]
    if 'fill' in row:
        for t in FILL_TAGS:
            groups.pop(t, None)
        fill, f = row['fill'], row.get('f') or {}
        if fill in ('unique', 'forced', 'location'):
            groups[FILLS[fill][0]] = [(FILLS[fill][0], fid(f.get('what')))]
        elif fill == 'created':
            groups['ALCO'] = [('ALCO', fid(f.get('what')))]
            groups['ALCA'] = [('ALCA', struct.pack('<hH', int(f.get('at', 0)), 0x8000 if f.get('inside') else 0))]
            groups['ALCL'] = [('ALCL', struct.pack('<I', int(f.get('level', 0))))]
        elif fill == 'location_ref':
            groups['ALFA'] = [('ALFA', struct.pack('<I', int(f.get('alias', 0))))]
            if key(f.get('reftype')):
                groups['ALRT'] = [('ALRT', fid(f['reftype']))]
            if key(f.get('keyword')):
                groups['KNAM'] = [('KNAM', fid(f['keyword']))]
        elif fill == 'near':
            groups['ALNA'] = [('ALNA', struct.pack('<I', int(f.get('alias', 0))))]
            groups['ALNT'] = [('ALNT', struct.pack('<I', int(f.get('type', 0))))]
        elif fill == 'event':
            groups['ALFE'] = [('ALFE', str(f.get('event', '')).encode('latin-1')[:4].ljust(4, b'\0'))]
            groups['ALFD'] = [('ALFD', str(f.get('data', '')).encode('latin-1')[:4].ljust(4, b'\0'))]
        elif fill == 'external':
            groups['ALEQ'] = [('ALEQ', fid(f.get('quest')))]
            groups['ALEA'] = [('ALEA', struct.pack('<I', int(f.get('alias', 0))))]
    if 'conds' in row:
        groups['CTDA'] = conds_encode(row['conds'], [x for x in old if x[0] in COND_TAGS], fid_of)
    if 'keywords' in row:
        ks = [key(k) for k in row['keywords'] if key(k)]
        groups['KSIZ'] = [('KSIZ', struct.pack('<I', len(ks)))] if ks else []
        groups['KWDA'] = [('KWDA', b''.join(struct.pack('<I', fid_of(k)) for k in ks))] if ks else []
    if 'items' in row:
        its = [i for i in row['items'] if key(i.get('item'))]
        counted = 'COCT' in groups or 'CNTO' not in groups      # (a few of the game's have items with no count)
        groups['COCT'] = [('COCT', struct.pack('<I', len(its)))] if its and counted else []
        groups['CNTO'] = [('CNTO', struct.pack('<Ii', fid_of(key(i['item'])), int(i.get('count', 1)))) for i in its]
    for t, k in (('ALSP', 'spells'), ('ALFC', 'factions'), ('ALPC', 'packages')):
        if k in row:
            groups[t] = [(t, fid(x)) for x in row[k] if key(x)]
    if 'display' in row:
        groups['ALDN'] = [('ALDN', fid(row['display']))] if key(row['display']) else []
    for t, k in (('SPOR', 'spor'), ('OCOR', 'ocor'), ('GWOR', 'gwor'), ('ECOR', 'ecor')):
        if k in row:
            groups[t] = [(t, fid(row[k]))] if key(row[k]) else []
    if 'voice' in row and not row.get('location'):
        groups['VTCK'] = [('VTCK', fid(row['voice']))]           # (none = 0, as the game's own reference aliases)
    if 'VTCK' not in groups and not row.get('location'):
        groups['VTCK'] = [('VTCK', b'\0\0\0\0')]                  # (every reference alias has one: none)
    groups['ALED'] = [('ALED', b'')]
    out = [f for t in ALIAS_ORDER for f in groups.pop(t, [])]
    return out + [f for fs in groups.values() for f in fs]         # (anything else: kept, after)


def _aliases(fields, key_of, name_of):
    """A quest's aliases, read only for now: [{id, name, location (bool), fill, what: [key, name]}]."""
    out = []
    for t, b in fields:
        if t in ('ALST', 'ALLS') and len(b) >= 4:
            out.append({'id': struct.unpack('<I', b[:4])[0], 'location': t == 'ALLS', 'name': '', 'fill': 'conditions',
                        'what': ''})
        elif out and t == 'ALID':
            out[-1]['name'] = b.rstrip(b'\0').decode('cp1252', 'replace')
        elif out and t in dict(ALIAS_FILLS) and out[-1]['fill'] == 'conditions':
            out[-1]['fill'] = dict(ALIAS_FILLS)[t]
            if t in ('ALUA', 'ALFR', 'ALCO', 'ALFL', 'ALEQ') and len(b) == 4:
                v = struct.unpack('<I', b)[0]
                out[-1]['what'] = [key_of(v), name_of(v)] if v else ''
    return out


# ---------- scenes: phases (HNAM … HNAM), actors (ALID LNAM DNAM), actions (ANAM type … ANAM), then the tail (old
# script data, PNAM the quest, INAM, VNAM) and the scene's own conditions after it. Measured over the game's 2,161. ----
SCENE_HEAD = ('EDID', 'VMAD', 'FNAM')
SCENE_ACTION_KINDS = {0: 'Dialogue', 1: 'Package', 2: 'Timer'}
SCENE_ACTOR_FLAGS = {0x1: 'No player activation', 0x2: 'Optional'}
SCENE_BEHAVIOUR = {0x1: 'Pauses on death', 0x2: 'Ends on death', 0x4: 'Pauses in combat', 0x8: 'Ends in combat',
                   0x10: 'Pauses in dialogue', 0x20: 'Ends in dialogue', 0x40: 'Pauses when hit or seen',
                   0x80: 'Ends when hit or seen'}
SCENE_ACTION_FLAGS = {0x8000: 'Faces the target', 0x10000: 'Loops', 0x20000: 'Looks at the player'}
SCENE_EMOTIONS = ['Neutral', 'Anger', 'Disgust', 'Fear', 'Sad', 'Happy', 'Surprise', 'Puzzled']
SCRIPT_TAGS = ('SCHR', 'SCDA', 'SCTX', 'QNAM', 'SCRO')
# (a dialogue action's optional fields, in the order the game writes them, with the CK's defaults)
SCENE_TALK = [('HTID', '<i', 'headtrack', -1), ('DMAX', '<f', 'loop_max', 10.0), ('DMIN', '<f', 'loop_min', 1.0),
              ('DEMO', '<I', 'emotion', 0), ('DEVA', '<I', 'strength', 0)]


def _scene_parts(fields):
    """{phases: [[fields between the HNAMs]], actors: [[ALID …]], actions: [(type, [fields between the ANAMs])],
    body: (start, end), tail: [fields], conds: (start, end)}: the scene's own conditions are the run at the very end."""
    n = 0
    while n < len(fields) and fields[n][0] in SCENE_HEAD:
        n += 1
    start = n
    phases, actors, actions = [], [], []
    while n < len(fields) and fields[n][0] == 'HNAM':
        m = n + 1
        while m < len(fields) and fields[m][0] != 'HNAM':
            m += 1
        phases.append(fields[n + 1:m])
        n = m + 1
    while n < len(fields) and fields[n][0] == 'ALID':
        m = n + 1
        while m < len(fields) and fields[m][0] in ('LNAM', 'DNAM'):
            m += 1
        actors.append(fields[n:m])
        n = m
    while n < len(fields) and fields[n][0] == 'ANAM' and len(fields[n][1]) == 2:
        kind = struct.unpack('<H', fields[n][1])[0]
        m = n + 1
        while m < len(fields) and not (fields[m][0] == 'ANAM' and not fields[m][1]):
            m += 1
        actions.append((kind, fields[n + 1:m]))
        n = m + 1
    end = n
    c0 = len(fields)
    while c0 > end and fields[c0 - 1][0] in COND_TAGS:
        c0 -= 1
    return {'phases': phases, 'actors': actors, 'actions': actions, 'body': (start, end), 'tail': fields[end:c0],
            'conds': (c0, len(fields))}


def _u32(fs, tag, default=0, fmt='<I', which=0):
    got = [b for t, b in fs if t == tag and len(b) == 4]
    return struct.unpack(fmt, got[which])[0] if len(got) > which else default


def _phase_cuts(ph):
    nexts = [k for k, (t, _b) in enumerate(ph) if t == 'NEXT']
    return (nexts[0] if nexts else len(ph)), (nexts[1] if len(nexts) > 1 else len(ph))


def _scene_phase_decode(ph, n, key_of, name_of):
    a, b = _phase_cuts(ph)

    def conds(fs):
        return [cond_decode(x, e, j, key_of, name_of) for j, (x, e) in enumerate(_cond_groups(fs))]
    return {'name': tes4z(next((x for t, x in ph if t == 'NAM0'), b'')), '_n': n,
            'start': conds([f for f in ph[:a] if f[0] in COND_TAGS]),
            'done': conds([f for f in ph[a:b] if f[0] in COND_TAGS]),
            'width': _u32(ph, 'WNAM', None)}


def _scene_phase_encode(row, old, fid_of):
    n = row.get('_n')
    ph = old[n] if isinstance(n, int) and 0 <= n < len(old) else []
    a, b = _phase_cuts(ph)
    start = [f for f in ph[:a] if f[0] in COND_TAGS]
    done = [f for f in ph[a:b] if f[0] in COND_TAGS]
    out = [('HNAM', b''), ('NAM0', str(row.get('name') or '').encode('cp1252', 'replace') + b'\0')]
    out += conds_encode(row['start'], start, fid_of) if 'start' in row else start
    out.append(('NEXT', b''))
    out += conds_encode(row['done'], done, fid_of) if 'done' in row else done
    out += [f for f in ph[a:b] if f[0] in SCRIPT_TAGS]         # (old script data, kept where it was)
    out.append(('NEXT', b''))
    out += [f for f in ph[b:] if f[0] in SCRIPT_TAGS]
    w = row.get('width', None if ph else 200)
    if w is not None:
        out.append(('WNAM', struct.pack('<I', int(w))))
    out.append(('HNAM', b''))
    return out


def _scene_action_decode(kind, fs, n, key_of, name_of):
    def form(v):
        return [key_of(v), name_of(v)] if v else ''
    d = {'type': kind, '_n': n, 'name': tes4z(next((b for t, b in fs if t == 'NAM0'), b'')),
         'actor': _u32(fs, 'ALID', -1, '<i'), 'index': _u32(fs, 'INAM'), 'flags': _u32(fs, 'FNAM'),
         'start': _u32(fs, 'SNAM'), 'end': _u32(fs, 'ENAM')}
    if kind == 0:
        d['topic'] = form(_u32(fs, 'DATA'))
        for tag, fmt, k, dflt in SCENE_TALK:
            d[k] = _u32(fs, tag, dflt, fmt)
    elif kind == 1:
        d['packages'] = [form(struct.unpack('<I', b)[0]) for t, b in fs if t == 'PNAM' and len(b) == 4]
    elif kind == 2:
        d['seconds'] = _u32(fs, 'SNAM', 0.0, '<f', 1)
    return d


def _scene_action_encode(row, old, fid_of):
    n = row.get('_n')
    kind = int(row.get('type', 0))
    ok, fs = old[n] if isinstance(n, int) and 0 <= n < len(old) else (None, [])
    fs = fs if ok == kind else []
    has = {t for t, _b in fs}

    def fk(v):
        return fid_of(v[0] if isinstance(v, list) else v) if v else 0
    out = [('ANAM', struct.pack('<H', kind)), ('NAM0', str(row.get('name') or '').encode('cp1252', 'replace') + b'\0'),
           ('ALID', struct.pack('<i', int(row.get('actor', -1)))), ('INAM', struct.pack('<I', int(row.get('index', 0))))]
    if int(row.get('flags', 0)) or 'FNAM' in has:
        out.append(('FNAM', struct.pack('<I', int(row.get('flags', 0)))))
    out += [('SNAM', struct.pack('<I', int(row.get('start', 0)))), ('ENAM', struct.pack('<I', int(row.get('end', 0))))]
    if kind == 0:
        out.append(('DATA', struct.pack('<I', fk(row.get('topic')))))
        # (the optional ones the action had, a changed one, and every one before the last written: the game's order)
        want = [not fs or tag in has or row.get(k, dflt) != dflt for tag, _f, k, dflt in SCENE_TALK]
        last = max((k for k, w in enumerate(want) if w), default=-1)
        for tag, fmt, k, dflt in SCENE_TALK[:last + 1]:
            v = row.get(k, dflt)
            out.append((tag, struct.pack(fmt, float(v) if fmt == '<f' else int(v))))
    elif kind == 1:
        out += [('PNAM', struct.pack('<I', fk(p))) for p in row.get('packages', []) if p]
    elif kind == 2:
        out.append(('SNAM', struct.pack('<f', float(row.get('seconds', 0)))))
        out += [f for f in fs if f[0] in SCRIPT_TAGS]
    out.append(('ANAM', b''))
    return out


def _scene_decode(fields, key_of, name_of):
    p = _scene_parts(fields)
    c0, c1 = p['conds']
    return {'phases': [_scene_phase_decode(ph, n, key_of, name_of) for n, ph in enumerate(p['phases'])],
            'actors': [{'alias': _u32(a, 'ALID', -1, '<i'), 'flags': _u32(a, 'LNAM', None),
                        'behaviour': _u32(a, 'DNAM', None), '_n': n} for n, a in enumerate(p['actors'])],
            'actions': [_scene_action_decode(k, fs, n, key_of, name_of) for n, (k, fs) in enumerate(p['actions'])],
            'conds': [cond_decode(b, x, n, key_of, name_of) for n, (b, x) in enumerate(_cond_groups(fields[c0:c1]))],
            'fragments': any(t == 'VMAD' for t, _b in fields)}


def _scene_apply(fields, v, fid_of, vmad_given=False):
    p = _scene_parts(fields)
    at = next((n for n, (t, _b) in enumerate(fields) if t == 'VMAD'), None)
    order = [r.get('_n') for r in v.get('phases', [])]
    if 'phases' in v and at is not None and not vmad_given and order != list(range(len(p['phases']))):
        # (a scene's phase fragments name their phase by number: they follow the phases (by _n, where each stood in
        # the record as it was), a taken-out phase's go. vmad_given: the change brings the VMAD, kept in step already)
        d = vmad.decode(fields[at][1], lambda x: x, lambda x: '', 'SCEN')
        if d is None:
            raise ValueError('This scene\'s scripts can\'t be read, so its phases can be changed here, not added, '
                             'taken out or moved.')
        if d.get('scene'):
            moved = {o: k for k, o in enumerate(order) if isinstance(o, int) and 0 <= o < len(p['phases'])}
            fields = list(fields)
            fields[at] = ('VMAD', vmad.encode(vmad.scene_phases_moved(d, moved), lambda x: x))
    if 'phases' in v:
        phases = [f for r in v['phases'] for f in _scene_phase_encode(r, p['phases'], fid_of)]
    else:
        phases = [f for ph in p['phases'] for f in [('HNAM', b'')] + ph + [('HNAM', b'')]]
    if 'actors' in v:
        actors = []
        for r in v['actors']:
            n = r.get('_n')
            new = not (isinstance(n, int) and 0 <= n < len(p['actors']))
            actors.append(('ALID', struct.pack('<i', int(r['alias']))))
            for tag, k, dflt in (('LNAM', 'flags', 0), ('DNAM', 'behaviour', 0x1A)):
                x = r.get(k, dflt if new else None)
                if x is not None:
                    actors.append((tag, struct.pack('<I', int(x))))
    else:
        actors = [f for a in p['actors'] for f in a]
    if 'actions' in v:
        actions = [f for r in v['actions'] for f in _scene_action_encode(r, p['actions'], fid_of)]
    else:
        actions = [f for k, fs in p['actions'] for f in [('ANAM', struct.pack('<H', k))] + fs + [('ANAM', b'')]]
    c0, c1 = p['conds']
    conds = conds_encode(v['conds'], fields[c0:c1], fid_of) if 'conds' in v else fields[c0:c1]
    return fields[:p['body'][0]] + phases + actors + actions + p['tail'] + conds


def _qust_conds(fields, which):
    """(start, end) of a quest's dialogue conditions (which 'CTDA': the run just before NEXT) or event conditions
    ('NEXT': the run just after it). A quest without NEXT: an empty run where NEXT would go."""
    nx = next((n for n, (t, _b) in enumerate(fields) if t == 'NEXT'), None)
    if nx is None:
        nx = next((n for n, (t, _b) in enumerate(fields) if t in ('INDX', 'QOBJ', 'ANAM', 'ALST', 'ALLS')), len(fields))
        return nx, nx
    if which == 'CTDA':
        a = nx
        while a > 0 and fields[a - 1][0] in COND_TAGS:
            a -= 1
        return a, nx
    b = nx + 1
    while b < len(fields) and fields[b][0] in COND_TAGS:
        b += 1
    return nx + 1, b


def _cond_block(fields):
    """(start, end) of the record's own run of conditions (outside any effect), or None."""
    eff_start, _e, eff_end = _effects(fields)
    for n, (t, _b) in enumerate(fields):
        if t in ('PRKE', 'PKCU'):
            break                           # (a perk's effects and a package's procedure hold conditions of their own)
        if t == 'CTDA' and not (eff_start <= n < eff_end):
            m = n
            while m < len(fields) and fields[m][0] in COND_TAGS:
                m += 1
            return n, m
    return None


def decode(rtype, fields, name_of, key_of, text_of, show=None):
    """The record's fields as the page shows them: [{path, label, kind, value…}]. fields: [(tag, bytes)] as the
    load order has them, form IDs global. name_of(fid) -> text, key_of(fid) -> key, text_of(tag, bytes) -> str.
    show: other specs than SHOW[rtype] (a repeated part of a record, as a body part's fields)."""
    by = {}
    for t, b in fields:
        by.setdefault(t, []).append(b)
        if rtype == 'PACK' and t == 'PKCU':
            break                           # (a package's own fields; its data and tree are read by their kinds)
    out = []
    for spec in (SHOW.get(rtype, []) if show is None else show):
        tag = spec[0]
        if isinstance(spec[1], list):
            b = (by.get(tag) or [None])[0]
            if b is None and (rtype, tag) in SHOW_EMPTY:
                b = bytes(SHOW_EMPTY[(rtype, tag)])     # (shown as zeros so it can be set; zero again writes nothing)
            if b is None:
                continue
            for m in spec[1]:
                name, fmt, off, label, kind = m[:5]
                if off + struct.calcsize(fmt) > len(b):
                    if (rtype, tag, name) not in MEMBER_DEFAULT:
                        continue
                    v = MEMBER_DEFAULT[(rtype, tag, name)]      # (a field older records stop short of: its default)
                else:
                    v = struct.unpack_from(fmt, b, off)[0]
                if kind == 'color':
                    v = _hex(v)
                if kind == 'hours':         # (a response's reset time: hours x 2730 in a u16, as xEdit reads it; 4
                    v, kind = round(v / 2730, 4), 'float'     # decimals so every one of the game's lays back exactly)
                item = {'path': tag + '.' + name, 'label': label, 'kind': kind, 'value': v}
                if kind in ('enum', 'flags'):
                    item['choices'] = [[k, n] for k, n in m[5].items()]
                if kind == 'fid':
                    item['value'], item['name'] = (key_of(v), name_of(v)) if v else ('', '')
                out.append(item)
            continue
        label, kind = spec[1], spec[2]
        if kind == 'alttex':                # (alternate textures: a texture set on a named shape of the model)
            b = (by.get(tag) or [None])[0]
            rows = []
            if b and len(b) >= 4:
                p, n = 4, struct.unpack_from('<I', b, 0)[0]
                for j in range(n):
                    if p + 4 > len(b):
                        break
                    ln = struct.unpack_from('<I', b, p)[0]
                    name = b[p + 4:p + 4 + ln].decode('cp1252', 'replace')
                    fid, ix = struct.unpack_from('<Ii', b, p + 4 + ln)
                    rows.append({'shape': name, 'set': [key_of(fid), name_of(fid)] if fid else '', 'index': ix, '_n': j})
                    p += 12 + ln
            out.append({'path': tag, 'label': label, 'kind': 'alttex', 'value': rows})
            continue
        if kind == 'model':                 # (a model's path under meshes: Choose… and Import… in the page, models.js)
            out.append({'path': tag, 'label': label, 'kind': 'model',
                        'value': (by.get(tag) or [b''])[0].rstrip(b'\0').decode('cp1252', 'replace')})
            continue
        if kind == 'str':
            out.append({'path': tag, 'label': label, 'kind': 'text',
                        'value': (by.get(tag) or [b''])[0].rstrip(b'\0').decode('cp1252', 'replace')})
            continue
        if kind == 'strs':                  # (a repeated text field, one a line: a descriptor's sound files)
            out.append({'path': tag, 'label': label, 'kind': 'text', 'long': True,
                        'value': '\n'.join(b.rstrip(b'\0').decode('cp1252', 'replace') for b in by.get(tag, []))})
            continue
        if kind == 'floats':                # (one field of float32s, shown as "1.5, 3, 4.25")
            b = (by.get(tag) or [b''])[0]
            out.append({'path': tag, 'label': label, 'kind': 'text',
                        'value': ', '.join(_float_text(v) for v in struct.unpack('<%df' % (len(b) // 4), b[:len(b) // 4 * 4]))})
            continue
        if kind == 'lstring':
            out.append({'path': tag, 'label': label, 'kind': 'text', 'value': text_of(tag, (by.get(tag) or [b''])[0]),
                        'long': tag in ('DESC', 'CNAM') and rtype != 'COBJ'})
        elif kind == 'fid':
            b = (by.get(tag) or [None])[0]
            v = struct.unpack_from('<I', b)[0] if b and len(b) >= 4 else 0
            out.append({'path': tag, 'label': label, 'kind': 'fid', 'value': key_of(v) if v else '', 'name': name_of(v) if v else ''})
        elif kind == 'fids':
            vs = [x for b in by.get(tag, []) for x in struct.unpack('<%dI' % (len(b) // 4), b)]
            out.append({'path': tag, 'label': label, 'kind': 'fids', 'value': [[key_of(v), name_of(v)] for v in vs]})
        elif kind == 'list':
            members = spec[3]
            rows = []
            for j, b in enumerate(by.get(tag, [])):
                row = {}
                for name, fmt, off, _lab, mk in members:
                    v = struct.unpack_from(fmt, b, off)[0] if off + struct.calcsize(fmt) <= len(b) else 0
                    row[name] = [key_of(v), name_of(v)] if mk == 'fid' else v
                if tag in COED_LISTS:
                    row['_n'] = j               # (which entry it is: its owner and health data stay with it)
                rows.append(row)
            out.append({'path': tag, 'label': label, 'kind': 'list', 'value': rows,
                        'columns': [[n, lab, mk] for n, _f, _o, lab, mk in members]})
        elif kind == 'responses':
            out.append({'path': tag, 'label': label, 'kind': 'responses',
                        'value': [_line_decode(ln, n, key_of, name_of, text_of) for n, ln in enumerate(_lines(fields)[0])]})
        elif kind == 'buttons':
            out.append({'path': tag, 'label': label, 'kind': 'buttons',
                        'value': [_button_decode(bt, n, key_of, name_of, text_of) for n, bt in enumerate(_buttons(fields)[0])]})
        elif kind == 'stages':
            out.append({'path': tag, 'label': label, 'kind': 'stages',
                        'value': [_stage_decode(st, n, key_of, name_of, text_of) for n, st in enumerate(_quest_blocks(fields)[0])]})
        elif kind == 'objectives':
            out.append({'path': tag, 'label': label, 'kind': 'objectives',
                        'value': [_objective_decode(ob, n, key_of, name_of, text_of) for n, ob in enumerate(_quest_blocks(fields)[1])]})
        elif kind == 'aliases':
            out.append({'path': tag, 'label': label, 'kind': 'aliases',
                        'value': [_alias_decode(a, n, key_of, name_of) for n, a in enumerate(_alias_blocks(fields)[0])]})
        elif kind == 'gmst':
            b = (by.get(tag) or [b''])[0]
            gk = gmst_kind(fields)
            if gk == 'text':
                out.append({'path': tag, 'label': label, 'kind': 'text', 'value': text_of(tag, b)})
            elif len(b) == 4:
                v = struct.unpack('<f' if gk == 'float' else '<I' if gk == 'bool' else '<i', b)[0]
                item = {'path': tag, 'label': label, 'kind': 'enum' if gk == 'bool' else gk, 'value': v}
                if gk == 'bool':
                    item['choices'] = [[0, 'False'], [1, 'True']]
                out.append(item)
        elif kind == 'perktree':
            out.append({'path': tag, 'label': label, 'kind': 'perktree',
                        'value': [_node_decode(nd, n, key_of, name_of) for n, nd in enumerate(_tree_nodes(fields)[1])]})
        elif kind == 'dest':
            out.append({'path': tag, 'label': label, 'kind': 'dest', 'value': _dest_decode(fields, key_of, name_of),
                        'flagnames': [[b, n] for b, n in DEST_FLAGS.items()]})
        elif kind == 'mgefsounds':
            out.append({'path': tag, 'label': label, 'kind': 'mgefsounds', 'value': _sndd_decode(fields, key_of, name_of),
                        'types': [[b, n] for b, n in MGEF_SOUNDS.items()]})
        elif kind == 'furnmarkers':
            out.append({'path': tag, 'label': label, 'kind': 'furnmarkers', 'value': _furn_decode(fields, key_of, name_of),
                        'types': [[b, n] for b, n in FURN_TYPES.items()], 'points': [[b, n] for b, n in FURN_POINTS.items()]})
        elif kind == 'perkfx':
            out.append({'path': tag, 'label': label, 'kind': 'perkfx',
                        'value': [_perkfx_decode(sec, n, key_of, name_of) for n, sec in enumerate(_perk_sections(fields)[1])]})
        elif kind == 'colors':
            got = _colors_decode(spec, fields)
            if got:
                out.append({'path': tag, 'label': label, 'kind': 'colors', 'rows': list(got[0]), 'cols': list(got[1]),
                            'value': got[2]})
        elif kind == 'entries':
            out.append({'path': tag, 'label': label, 'kind': 'list', 'value': _entries_decode(spec, fields, key_of, name_of),
                        'columns': [[n, lab, mk] for n, _f, _o, lab, mk in spec[4]]})
        elif kind == 'pkdata':
            got = _pack_data(fields)
            vals, idx = (got[0], got[1]) if got else ([], [])
            out.append({'path': tag, 'label': label, 'kind': 'pkdata',
                        'value': [_pkdata_decode(one, n, idx[n][0] if n < len(idx) and idx[n] else n, key_of, name_of)
                                  for n, one in enumerate(vals)]})
        elif kind == 'pktree':
            branches, names, _b, _n = _pack_tree(fields)
            out.append({'path': tag, 'label': label, 'kind': 'pktree', 'value': _pktree_decode(branches, key_of, name_of),
                        'inputs': [{'index': i, 'name': nm, 'public': bool(fl & 1)} for i, nm, fl in names]})
        elif kind == 'face':
            out.append({'path': tag, 'label': label, 'kind': 'face', 'value': _face_decode(fields),
                        'sliders': [list(x) for x in FACE_SLIDERS], 'presets': [[n, lab] for n, _k, lab in FACE_PRESETS]})
        elif kind == 'racehead':
            secs = _race_head(fields)[1]
            out.append({'path': tag, 'label': label, 'kind': 'racehead', 'tint_kinds': [[k, n] for k, n in TINT_KINDS.items()],
                        'value': {sex: _race_head_decode(secs[sex], key_of, name_of) if sex in secs else None
                                  for sex in ('male', 'female')}})
        elif kind == 'smquests':
            out.append({'path': tag, 'label': label, 'kind': 'smquests',
                        'value': [dict(r, quest=[key_of(r['quest']), name_of(r['quest'])]) for r in _sm_quests(fields)[0]]})
        elif kind == 'scene':
            out.append(dict(value=_scene_decode(fields, key_of, name_of), path=tag, label=label, kind='scene',
                            kinds=[[k, n] for k, n in SCENE_ACTION_KINDS.items()], emotions=SCENE_EMOTIONS,
                            actor_flags=[[k, n] for k, n in SCENE_ACTOR_FLAGS.items()],
                            behaviour=[[k, n] for k, n in SCENE_BEHAVIOUR.items()],
                            action_flags=[[k, n] for k, n in SCENE_ACTION_FLAGS.items()]))
        elif kind == 'qconds':
            a, b = _qust_conds(fields, tag)
            out.append({'path': tag, 'label': label, 'kind': 'conds',
                        'value': [cond_decode(x, y, n, key_of, name_of) for n, (x, y) in enumerate(_cond_groups(fields[a:b]))]})
        elif kind == 'conds':
            block = _cond_block(fields)
            got = _cond_groups(fields[block[0]:block[1]]) if block else []
            out.append({'path': tag, 'label': label, 'kind': 'conds',
                        'value': [cond_decode(b, x, n, key_of, name_of) for n, (b, x) in enumerate(got)]})
        elif kind == 'custom':              # (a field of its own shape: its decode gives its items)
            out += spec[3](fields, key_of, name_of, text_of)
        elif kind == 'effects':
            rows = []
            for n, (eid, efit, rest) in enumerate(_effects(fields)[1]):
                v = struct.unpack_from('<I', eid)[0] if len(eid) >= 4 else 0
                mag, area, dur = struct.unpack_from('<fII', efit) if len(efit) >= 12 else (0.0, 0, 0)
                conds = [cond_decode(b, x, k, key_of, name_of) for k, (b, x) in enumerate(_cond_groups(rest))]
                rows.append({'effect': [key_of(v), name_of(v)], 'magnitude': mag, 'area': area, 'duration': dur,
                             '_n': n, '_conds': len(conds), 'conds': conds})
            out.append({'path': tag, 'label': label, 'kind': 'list', 'value': rows,
                        'columns': [[n, lab, mk] for n, _f, _o, lab, mk in spec[3]]})
    return out


def _effects(fields):
    """(where the effects start, [(EFID bytes, EFIT bytes, [its condition fields])], where they end)."""
    start = next((n for n, (t, _b) in enumerate(fields) if t == 'EFID'), None)
    if start is None:
        return len(fields), [], len(fields)
    effs, n = [], start
    while n < len(fields) and fields[n][0] == 'EFID':
        eid = fields[n][1]
        n += 1
        efit = fields[n][1] if n < len(fields) and fields[n][0] == 'EFIT' else b''
        n += 1 if efit else 0
        rest = []
        while n < len(fields) and fields[n][0] in ('CTDA', 'CIS1', 'CIS2'):
            rest.append(fields[n])
            n += 1
        effs.append((eid, efit, rest))
    return start, effs, n


def apply(rtype, fields, changes, fid_of, text_bytes, show=None, order=None):
    """fields ([(tag, bytes)], form IDs as the plugin writes them) with changes ({path: value}) laid in.
    fid_of(key) -> form ID as written; text_bytes(str) -> a text field's bytes. show / order: other specs and field
    order than SHOW[rtype] / ORDER[rtype] (a repeated part of a record)."""
    fields = list(fields)
    specs = {s[0]: s for s in (SHOW.get(rtype, []) if show is None else show)}

    order = ORDER.get(rtype) if order is None else order

    def where(tag):
        """Where a field the record hasn't got goes: after the last field that comes before it, else at the end.
        A race stops looking at its body data (NAM1): MNAM, ANAM, MODT… repeat after it."""
        if not order or tag not in order:
            return len(fields)
        before = set(order[:order.index(tag)])
        at = 0
        for n, (t, _x) in enumerate(fields):
            if (rtype, t) in (('RACE', 'NAM1'), ('PACK', 'PKCU')):
                break                       # (a package's data, tree and on-begin hold CNAM, QNAM… of their own)
            if t in before:
                at = n + 1
        return at

    def put(tag, b):
        for n, (t, _x) in enumerate(fields):
            if t == tag:
                fields[n] = (tag, b)
                return
            if rtype == 'PACK' and t == 'PKCU':
                break                       # (a package's own CNAM / QNAM are before PKCU; later ones are others')
        if rtype == 'REGN' and tag in REGN_SECTION:
            _regn_insert(fields, tag, b)
            return
        if rtype == 'RACE' and tag in RACE_TAIL:
            _race_insert(fields, tag, b)
            return
        fields.insert(where(tag), (tag, b))
    if changes.get('_qnam') and rtype == 'NPC_':             # (Character › Update NPC Body Tint Colors: exact floats)
        qb = struct.pack('<3f', *[float(v) for v in changes['_qnam']])
        if any(t == 'QNAM' for t, _b in fields):
            fields = [(t, qb if t == 'QNAM' else b) for t, b in fields]
        else:
            at = next((n for n, (t, _b) in enumerate(fields) if t in ('NAM9', 'NAMA', 'TINI')), len(fields))
            fields.insert(at, ('QNAM', qb))
    if rtype == 'REGN' and changes.get('_areas') is not None:
        fields = regn_set_areas(fields, changes['_areas'])
    if changes.get('_obnd') and any(t == 'OBND' for t, _b in fields):     # (World › Check models › Update bounds)
        fields = [(t, struct.pack('<6h', *[int(v) for v in changes['_obnd']]) if t == 'OBND' else b) for t, b in fields]
    if changes.get('_only'):
        keep = set(changes['_only'])
        fields = [(t, b) for t, b in fields if t in keep]
    for path, value in changes.items():
        if path.startswith('_'):
            continue
        if path == 'EDID':
            if value:
                put('EDID', str(value).encode('ascii') + b'\0')
            else:
                fields = [(t, b) for t, b in fields if t != 'EDID']
            continue
        if path == 'VMAD':                  # (scripts attached: vmad.py's shape; none left = no VMAD)
            fields = [(t, b) for t, b in fields if t != 'VMAD']
            if value and value.get('scripts'):
                at = 1 if fields and fields[0][0] == 'EDID' else 0
                fields.insert(at, ('VMAD', vmad.encode(value, fid_of)))
            continue
        own = specs.get(path.split('.')[0])
        if own is not None and len(own) > 3 and own[2] == 'custom':
            fields = own[4](fields, path, value, fid_of, text_bytes)     # (a field of its own shape)
            continue
        tag, _, member = path.partition('.')
        spec = specs.get(tag)
        if spec is None:
            raise ValueError('%s %s can\'t be changed here.' % (rtype, path))
        if member:
            m = next(m for m in spec[1] if m[0] == member)
            _n, fmt, off, _l, kind = m[:5]
            cur = next((b for t, b in fields if t == tag), None)
            if cur is None and (rtype, tag) == ('SMQN', 'MNAM'):
                cur = bytes(4)              # (made with its flag: see the end)
            if cur is None and (rtype, tag) in SHOW_EMPTY:
                if not value:
                    continue                # (left at none on a record that had none: nothing added)
                cur = bytes(SHOW_EMPTY[(rtype, tag)])
            if cur is None and (rtype, tag) in MAKE_EMPTY:
                cur = bytes(MAKE_EMPTY[(rtype, tag)])
            if cur is None:
                raise ValueError('%s has no %s to change.' % (rtype, tag))
            b = bytearray(cur)
            v = (fid_of(value) if kind == 'fid' else _unhex(value) if kind == 'color'
                 else max(0, min(65535, int(round(float(value) * 2730)))) if kind == 'hours'
                 else float(value) if fmt.endswith('f') else int(value))
            if off + struct.calcsize(fmt) > len(b):
                if (rtype, tag, member) in MEMBER_DEFAULT and v == MEMBER_DEFAULT[(rtype, tag, member)]:
                    continue                # (a record stopping short of it, left at its default: nothing added)
                b.extend(bytes(off + struct.calcsize(fmt) - len(b)))
            struct.pack_into(fmt, b, off, v)
            put(tag, bytes(b))
        elif spec[2] == 'lstring':
            if value == '' and not any(t == tag for t, _b in fields):
                continue                    # (no text, and none there before: a name it never had isn't added)
            put(tag, text_bytes(str(value)))
        elif spec[2] == 'alttex':
            # (the CK's Model Data › Alternate Textures: count, then a length-prefixed shape name, texture set, index each;
            # a row's name as typed, its bytes otherwise as the game's)
            rows = [r for r in (value or []) if r.get('shape')]
            b = struct.pack('<I', len(rows))
            for r in rows:
                nm = str(r['shape']).encode('cp1252', 'replace')
                st = r.get('set')
                b += struct.pack('<I', len(nm)) + nm + struct.pack('<Ii', fid_of(st[0] if isinstance(st, list) else st) if st else 0,
                                                                   int(r.get('index') or 0))
            have = any(t == tag for t, _b in fields)
            if not rows and not have:
                continue
            if not rows:
                fields = [(t, x) for t, x in fields if t != tag]
            elif have:
                put(tag, b)
            else:                           # (after its model's texture list, else after the model)
                model = next(m for m, (_t, sx) in MODEL_DATA.items() if sx == tag)
                tt = MODEL_DATA[model][0]
                at = max([n for n, (t, _x) in enumerate(fields) if t in (model, tt)] or [len(fields) - 1]) + 1
                fields.insert(at, (tag, b))
        elif spec[2] == 'model':
            # (a new model: its path, and the bounds worked out from it (record_edit); the old model's texture list
            # and alternate textures go, being the old mesh's. The same path laid back changes nothing, byte for byte)
            to = value.get('path', '') if isinstance(value, dict) else (value or '')
            cur = next((b for t, b in fields if t == tag), None)
            now = cur.rstrip(b'\0').decode('cp1252', 'replace') if cur else ''
            if str(to) == now:
                continue
            if to:
                put(tag, str(to).encode('cp1252', 'replace') + b'\0')
            else:
                fields = [(t, b) for t, b in fields if t != tag]
            drop = MODEL_DATA.get(tag, ())
            fields = [(t, b) for t, b in fields if t not in drop]
            ob = value.get('obnd') if isinstance(value, dict) else None
            if ob and any(t == 'OBND' for t, _b in fields):
                fields = [(t, struct.pack('<6h', *ob) if t == 'OBND' else b) for t, b in fields]
        elif spec[2] == 'str':
            if value:
                put(tag, str(value).encode('cp1252', 'replace') + b'\0')
            elif (rtype, tag) in KEEP_EMPTY and any(t == tag for t, _b in fields):
                put(tag, b'\0')
            else:
                fields = [(t, b) for t, b in fields if t != tag]
        elif spec[2] == 'strs':
            vals = [s.strip() for s in (value if isinstance(value, list) else str(value).splitlines()) if s.strip()]
            at = next((n for n, (t, _b) in enumerate(fields) if t == tag), None)
            fields = [(t, b) for t, b in fields if t != tag]
            at = at if at is not None else where(tag)
            fields[at:at] = [(tag, s.encode('cp1252', 'replace') + b'\0') for s in vals]
        elif spec[2] == 'floats':
            vals = [float(x) for x in str(value).replace(';', ',').split(',') if x.strip()]
            if vals:
                put(tag, struct.pack('<%df' % len(vals), *vals))
            else:
                fields = [(t, b) for t, b in fields if t != tag]
        elif spec[2] == 'fid':
            if value or ((rtype, tag) in KEEP_ZERO and any(t == tag for t, _b in fields)):
                put(tag, struct.pack('<I', fid_of(value) if value else 0))
            elif rtype == 'PACK':          # (only its own: the data, tree and on-begin have CNAM / QNAM too)
                own = next((n for n, (t, _b) in enumerate(fields) if t == 'PKCU'), len(fields))
                fields = [f for n, f in enumerate(fields) if not (n < own and f[0] == tag)]
            else:
                fields = [(t, b) for t, b in fields if t != tag]
        elif spec[2] == 'effects':
            # (a row that came from the record (_n) keeps its conditions; a new one has none)
            start, old, end = _effects(fields)
            block = []
            for row in value:
                n = row.get('_n')
                keep = old[n] if isinstance(n, int) and 0 <= n < len(old) else (b'', b'', [])
                efit = bytearray(keep[1] if len(keep[1]) == 12 else bytes(12))
                struct.pack_into('<fII', efit, 0, float(row.get('magnitude', 0)), int(row.get('area', 0)), int(row.get('duration', 0)))
                rest = conds_encode(row['conds'], keep[2], fid_of) if 'conds' in row else list(keep[2])
                block += [('EFID', struct.pack('<I', fid_of(row['effect']))), ('EFIT', bytes(efit))] + rest
            fields[start:end] = block
        elif spec[2] == 'responses':
            old, (r0, r1) = _lines(fields)
            fields[r0:r1] = [f for row in value for f in _line_encode(row, old, fid_of, text_bytes)]
        elif spec[2] == 'aliases':
            old, (a0, a1) = _alias_blocks(fields)
            fields[a0:a1] = [f for row in value for f in _alias_encode(row, old, fid_of)]
            ids = [int(row['id']) for row in value]
            nxt = struct.pack('<I', max(ids) + 1 if ids else 0)
            at = next((n for n, (t, _b) in enumerate(fields) if t == 'ANAM'), None)
            if at is not None:              # (ANAM: the next alias ID, never below what's there)
                if struct.unpack('<I', fields[at][1])[0] < max(ids, default=-1) + 1:
                    fields[at] = ('ANAM', nxt)
            elif ids:
                fields.insert(a0, ('ANAM', nxt))
        elif spec[2] == 'buttons':
            old, (b0, b1) = _buttons(fields)
            fields[b0:b1] = [f for row in value for f in _button_encode(row, old, fid_of, text_bytes)]
        elif spec[2] in ('stages', 'objectives'):
            stages, objectives, (s0, s1), (o0, o1) = _quest_blocks(fields, spans=True)
            if spec[2] == 'stages':
                fields[s0:s1] = [f for n, row in enumerate(value) for f in _stage_encode(row, stages, fid_of, text_bytes)]
            else:
                fields[o0:o1] = [f for row in value for f in _objective_encode(row, objectives, fid_of, text_bytes)]
        elif spec[2] == 'colors':
            _colors_apply(spec, fields, value)
        elif spec[2] == 'entries':
            old = next((b for t, b in fields if t == tag), None)
            if old is not None or value:    # (none there and none given: nothing added)
                put(tag, _entries_encode(spec, old or b'', value, fid_of))
        elif spec[2] == 'gmst':
            gk = gmst_kind(fields)
            if gk == 'text':
                put(tag, text_bytes(str(value)))
            else:
                put(tag, struct.pack('<f' if gk == 'float' else '<I' if gk == 'bool' else '<i',
                                     float(value) if gk == 'float' else int(value)))
        elif spec[2] == 'perktree':
            start, old = _tree_nodes(fields)
            fields[start:] = [f for row in value for f in _node_encode(row, old, fid_of)]
        elif spec[2] == 'dest':
            start, end, _h, _st = _dest_block(fields)
            new = _dest_encode(value, fields, fid_of)
            if start is None:
                if new:
                    at = where('DEST')
                    fields[at:at] = new
            else:
                fields[start:end] = new
        elif spec[2] == 'mgefsounds':
            # (one SNDD field: the game keeps an empty one on 839 effects without sounds, so an empty field stays)
            at = next((n for n, (t, _b) in enumerate(fields) if t == 'SNDD'), None)
            b = _sndd_encode(value, fid_of)
            if at is not None:
                fields[at] = ('SNDD', b)
            elif value:
                fields.insert(where('SNDD'), ('SNDD', b))
        elif spec[2] == 'furnmarkers':
            start, end, _g, _f = _furn_block(fields)
            new = _furn_encode(value, fields, fid_of)
            if start is None:
                if new:
                    at = where('ENAM')
                    fields[at:at] = new
            else:
                fields[start:end] = new
        elif spec[2] == 'perkfx':
            start, secs, end = _perk_sections(fields)
            fields[start:end] = [f for row in value for f in _perkfx_encode(row, secs, fid_of)]
        elif spec[2] == 'pkdata':
            got = _pack_data(fields)
            if got is None:
                raise ValueError('This package has no data inputs.')
            old, _idx, (d0, _d1) = got
            if len(value) != len(old) or sorted(r.get('_n') for r in value) != list(range(len(old))):
                raise ValueError('A package\'s data inputs come from its procedure: they can\'t be added or taken out.')
            block = [f for row in value for f in _pkdata_encode(row, old, fid_of)]
            fields[d0:d0 + sum(len(o) for o in old)] = block
        elif spec[2] == 'pktree':
            branches, _names, (b0, b1), _n = _pack_tree(fields)
            if not branches and value:
                raise ValueError('This package takes its procedure from its template.')
            fields[b0:b1] = _pktree_encode(value, branches, fid_of)
        elif spec[2] == 'scene':
            fields = _scene_apply(fields, value, fid_of, 'VMAD' in changes)
        elif spec[2] == 'racehead':
            fields = _race_head_apply(fields, value, fid_of)
        elif spec[2] == 'face':
            fields = _face_apply(fields, value, lambda t, fl: _order_at(rtype, fl, t))
        elif spec[2] == 'smquests':
            _old, (q0, q1) = _sm_quests(fields)
            if q0 == q1:
                q0 = q1 = where('QNAM')
            fields[q0:q1] = _sm_quests_encode(value, fid_of)
        elif spec[2] == 'qconds':
            if not any(t == 'NEXT' for t, _b in fields):
                fields.insert(where('NEXT'), ('NEXT', b''))
            a, b = _qust_conds(fields, tag)
            fields[a:b] = conds_encode(value, fields[a:b], fid_of)
        elif spec[2] == 'conds':
            block = _cond_block(fields)
            start, end = block if block else (where('CTDA'),) * 2
            fields[start:end] = conds_encode(value, fields[start:end], fid_of)
            for n, (t, _b) in enumerate(fields):
                # (its count, where the record keeps one; a package's CITCs are its branches': its own have none)
                if t == 'CITC' and rtype != 'PACK':
                    fields[n] = ('CITC', struct.pack('<I', len(value)))
        elif spec[2] in ('fids', 'list'):
            rows = value
            if spec[2] == 'fids':
                ids = [struct.pack('<I', fid_of(k)) for k in rows]
                # (a packed list with no count field keeps an empty field if it had one: an empty outfit)
                keep_empty = tag not in LIST_COUNT and any(t == tag for t, _b in fields)
                new = [(tag, x) for x in ids] if (tag in ONE_EACH and (rtype, tag) not in PACKED) or (rtype, tag) in ONE_EACH_IN else ([(tag, b''.join(ids))] if rows or keep_empty else [])
            else:
                size = LIST_SIZE.get((rtype, tag)) or LIST_SIZE[tag]
                old, coed = [], {}
                for n, (t, b) in enumerate(fields):
                    if t == tag:
                        old.append(b)
                    elif t == 'COED' and tag in COED_LISTS and n and fields[n - 1][0] == tag:
                        coed[len(old) - 1] = b
                # (rows that say which entry they came from (_n) take its bytes and its COED (owner, global, rank,
                # health %) wherever they now stand: until 2 Dec 2026 editing a container's contents, an inventory or a
                # leveled list dropped every entry's COED. Rows without one: by position, as before; new rows: plain)
                by_n = any(isinstance(r, dict) and isinstance(r.get('_n'), int) for r in rows)
                new = []
                for j, row in enumerate(rows):
                    src = row.get('_n') if by_n else j
                    src = src if isinstance(src, int) and 0 <= src < len(old) else None
                    b = bytearray(old[src]) if src is not None and len(old[src]) == size else bytearray(size)
                    for name, fmt, off, _lab, mk in spec[3]:
                        v = row.get(name, 0)
                        struct.pack_into(fmt, b, off, fid_of(v) if mk == 'fid' else float(v) if mk == 'float' else int(v))
                    new.append((tag, bytes(b)))
                    if src is not None and src in coed:
                        new.append(('COED', coed[src]))
            count_tag = LIST_COUNT.get(tag)
            # (the list replaces the old one where it stood, its count field just before it; else where it goes)
            at = next((n for n, (t, _b) in enumerate(fields) if t in (tag, count_tag)), None)
            fields = [(t, b) for t, b in fields if t not in (tag, count_tag) and not (tag in ('LVLO', 'CNTO') and t == 'COED')]
            if at is None:
                at = where(count_tag or tag)
            n = len(rows)
            block = ([(count_tag, struct.pack('<B' if count_tag == 'LLCT' else '<I', n))] if n and count_tag else []) + new
            fields[at:at] = block
    if rtype == 'MGEF' and 'ESCE' in changes:           # (counter effects: their count in DATA, u16 at 20, as xEdit reads it)
        for n, (t, b) in enumerate(fields):
            if t == 'DATA' and len(b) >= 22:
                b = bytearray(b)
                struct.pack_into('<H', b, 20, sum(1 for x, _y in fields if x == 'ESCE'))
                fields[n] = ('DATA', bytes(b))
    if rtype == 'SMQN' and 'DNAM.qflags' in changes:     # (quests to run: MNAM there exactly when its flag is on)
        some = int(changes['DNAM.qflags']) & 0x4
        has = any(t == 'MNAM' for t, _b in fields)
        if some and not has:
            fields.insert(where('MNAM'), ('MNAM', struct.pack('<I', int(changes.get('MNAM.run', 1)))))
        elif has and not some:
            fields = [(t, b) for t, b in fields if t != 'MNAM']
    if rtype == 'IMAD' or any((rtype, t) in COUNTED for t in changes):
        fields = _keep_counts(rtype, fields, changes)
    return fields


# ---------- Model on the object kinds (2 Dec 2026, a tester: "lack of import data model.nif like how it works in the CK")
# The CK's object windows all have Model + Edit…; Skyforge showed it on a few kinds only. A changed model drops its
# texture list (MODT…) and alternate textures (MODS…), which name the old mesh's parts, and gets new bounds (OBND).
MODEL_DATA = {'MODL': ('MODT', 'MODS'), 'MOD2': ('MO2T', 'MO2S'), 'MOD3': ('MO3T', 'MO3S'), 'MOD4': ('MO4T', 'MO4S'),
              'MOD5': ('MO5T', 'MO5S')}
MODEL_KINDS = ('STAT', 'MSTT', 'MISC', 'WEAP', 'AMMO', 'BOOK', 'KEYM', 'ALCH', 'INGR', 'SLGM', 'SCRL', 'ACTI', 'CONT',
               'DOOR', 'FURN', 'FLOR', 'TREE', 'LIGH', 'APPA',
               'PROJ', 'EXPL', 'HAZD', 'LVLN')     # (4 Dec 2026: the game's IDLM have no model; SCOL's is built from its parts)
for _t in MODEL_KINDS:
    if _t in SHOW and not any(sp[0] == 'MODL' for sp in SHOW[_t]):
        SHOW[_t].insert(1 if SHOW[_t] and SHOW[_t][0][0] == 'FULL' else 0, ('MODL', 'Model', 'model'))
for _t in ('TACT', 'ARTO', 'GRAS'):
    SHOW[_t] = [('MODL', sp[1], 'model') if sp[0] == 'MODL' and sp[2] == 'str' else sp for sp in SHOW[_t]]
SHOW['ARMA'] = [(sp[0], sp[1], 'model') if sp[0] in ('MOD2', 'MOD3', 'MOD4', 'MOD5') and sp[2] == 'str' else sp
                for sp in SHOW['ARMA']]
if 'ARMO' in SHOW and not any(sp[0] == 'MOD2' for sp in SHOW['ARMO']):
    _at = 1 if SHOW['ARMO'] and SHOW['ARMO'][0][0] == 'FULL' else 0
    SHOW['ARMO'][_at:_at] = [('MOD2', 'World model (male)', 'model'), ('MOD4', 'World model (female)', 'model')]
# which of a kind's model fields its bounds follow (an armour's are its world model's)
BOUNDS_FROM = {'ARMO': 'MOD2'}


# ---------- more of the CK's record-window fields (the record-window audit, 2 Dec 2026) ----------
# Where a field a record lacked goes: the order of xEdit's definitions, which the game's own records keep (learnt over
# Skyrim + DLC: MISC 1,015 records, KEYM 377, BOOK 1,042, AMMO 54, SCRL 99 with no record out of it; WEAP, ARMO,
# ALCH, INGR with a handful of rare fields only).
_DEST = 'DEST DSTD DMDL DMDT DSTF'
ORDER.update({
    'MISC': ('EDID VMAD OBND FULL MODL MODT MODS ICON MICO ' + _DEST + ' YNAM ZNAM KSIZ KWDA DATA').split(),
    'KEYM': ('EDID VMAD OBND FULL MODL MODT MODS ICON MICO ' + _DEST + ' YNAM ZNAM KSIZ KWDA DATA').split(),
    'SLGM': ('EDID OBND FULL MODL MODT MODS ICON MICO ' + _DEST + ' YNAM ZNAM KSIZ KWDA DATA SOUL SLCP NAM0').split(),
    'BOOK': ('EDID VMAD OBND FULL MODL MODT MODS ICON MICO DESC ' + _DEST + ' YNAM ZNAM KSIZ KWDA DATA INAM CNAM').split(),
    'AMMO': ('EDID OBND FULL MODL MODT MODS ICON MICO ' + _DEST + ' YNAM ZNAM DESC KSIZ KWDA DATA ONAM').split(),
    'ALCH': 'EDID OBND FULL KSIZ KWDA DESC MODL MODT MODS ICON MICO YNAM ZNAM ETYP DATA ENIT EFID EFIT CTDA'.split(),
    'INGR': ('EDID VMAD OBND FULL KSIZ KWDA MODL MODT MODS ICON MICO ' + _DEST + ' ETYP YNAM ZNAM DATA ENIT EFID EFIT CTDA').split(),
    'SCRL': ('EDID OBND FULL KSIZ KWDA MDOB ETYP DESC MODL MODT ' + _DEST + ' YNAM ZNAM DATA SPIT EFID EFIT CTDA').split(),
    'WEAP': ('EDID VMAD OBND FULL MODL MODT MODS ICON MICO EITM EAMT ' + _DEST + ' ETYP BIDS BAMT YNAM ZNAM KSIZ KWDA DESC '
             'NNAM INAM WNAM TNAM UNAM NAM9 NAM8 SNAM XNAM NAM7 DATA DNAM CRDT VNAM CNAM').split(),
    'ARMO': ('EDID VMAD OBND FULL EITM EAMT MOD2 MO2T MO2S ICON MICO MOD4 MO4T MO4S ICO2 MIC2 BODT BOD2 ' + _DEST +
             ' YNAM ZNAM BMCT ETYP BIDS BAMT RNAM KSIZ KWDA DESC MODL DATA DNAM TNAM').split(),
    'FLOR': ('EDID VMAD OBND FULL MODL MODT MODS ' + _DEST + ' KSIZ KWDA PNAM RNAM FNAM PFIG SNAM PFPC').split(),
})


def _add_fields(rtype, specs, after=None):
    """Fields added to a kind's Record panel, after the field 'after' (else at the end), each once."""
    have = {sp[0] for sp in SHOW[rtype]}
    new = [sp for sp in specs if sp[0] not in have]
    at = next((n + 1 for n, sp in enumerate(SHOW[rtype]) if sp[0] == after), len(SHOW[rtype]))
    SHOW[rtype][at:at] = new


# (the menu display object: the model the magic menu shows turning beside a spell, scroll or effect; ORDER for spells
# measured over Skyrim.esm's 827: EDID OBND FULL [MDOB] ETYP DESC SPIT, then the effects)
ORDER['SPEL'] = 'EDID OBND FULL KSIZ KWDA MDOB ETYP DESC SPIT EFID EFIT CTDA CIS1 CIS2'.split()
for _t in ('SPEL', 'SCRL', 'MGEF'):
    _add_fields(_t, [('MDOB', 'Menu display', 'fid')], after='FULL')

_SOUNDS = [('YNAM', 'Pick-up sound', 'fid'), ('ZNAM', 'Put-down sound', 'fid')]
for _t in ('MISC', 'KEYM', 'SLGM', 'BOOK', 'AMMO', 'ALCH', 'INGR', 'SCRL', 'WEAP', 'ARMO', 'APPA'):
    if _t in SHOW:
        _add_fields(_t, _SOUNDS)
_add_fields('WEAP', [('ETYP', 'Equip type', 'fid'), ('CNAM', 'Template', 'fid')])
# (the CK's Weapon window's sounds, impacts and the rest: xEdit's labels; all the game's weapons lay back, fields_tests)
_add_fields('WEAP', [('EAMT', [('amount', '<H', 0, 'Enchantment amount', 'int')]),
                     ('VNAM', [('level', '<I', 0, 'Detection sound level', 'enum', SOUND_LEVELS)]),
                     ('SNAM', 'Attack sound', 'fid'), ('XNAM', 'Attack sound (2D)', 'fid'), ('TNAM', 'Attack fail sound', 'fid'),
                     ('UNAM', 'Idle sound', 'fid'), ('NAM9', 'Equip sound', 'fid'), ('NAM8', 'Unequip sound', 'fid'),
                     ('INAM', 'Impact data set', 'fid'), ('BIDS', 'Block bash impact data set', 'fid'),
                     ('BAMT', 'Alternate block material', 'fid'), ('WNAM', '1st person model object', 'fid')])
_add_fields('ARMO', [('RNAM', 'Race', 'fid'), ('TNAM', 'Template armour', 'fid')])
for _t in ('ALCH', 'INGR'):
    _add_fields(_t, [('ETYP', 'Equip type', 'fid')])
for _t in ('FLOR', 'SLGM'):
    _add_fields(_t, [('KWDA', 'Keywords', 'fids')])


# ---------- base-record header flags (CK parity, 3 Dec 2026) ----------
# The record header's flags each kind of base record has, as the Creation Kit's windows show them: xEdit's
# wbDefinitionsTES5 (dev-4.1.6) record-level lists, verbatim; its "Unknown" bits, Compressed and Partial Form left out
# (not the user's). A change is kept as '_rflags' (the value of these bits only) and laid over at Save.
_NAV = [(26, 'Navmesh filter', 'Navmesh made round it: filter'), (27, 'Navmesh bounding box', 'Navmesh made round its bounding box'),
        (30, 'Navmesh ground', 'Navmesh made on top of it, as ground')]
_DIST = (15, 'Has distant LOD', 'Drawn far away in its world’s LOD')
_RAND = (16, 'Random anim start', 'Its animation starts at a random point')
_OBST = (25, 'Obstacle', 'Blocks the way: people walk round it')
_MARK = (23, 'Is marker', 'A marker: not seen in the game')
_HIDE = (9, 'Hidden from local map', 'Not drawn on the local map')
_PLAY = (2, 'Not playable', 'Hidden from the player’s inventory and the crafting menus')
BASE_FLAGS = {
    'ACTI': [(6, 'Has tree LOD', ''), (8, 'Must update anims', 'Animates even when not on screen'), _HIDE, _DIST, _RAND,
             (17, 'Dangerous', 'People keep away from it'), (20, 'Ignore object interaction', ''), _MARK, _OBST] + _NAV +
            [(29, 'Child can use', '')],
    'ALCH': [(29, 'Medicine', 'Counts as medicine')],
    'AMMO': [_PLAY], 'KEYM': [_PLAY], 'MISC': [_PLAY], 'WEAP': [_PLAY],
    'ARMO': [_PLAY, (6, 'Shield', 'Worn as a shield'), (15, 'Visible when distant', '')],
    'CONT': [_DIST, _RAND, _OBST] + _NAV,
    'DOOR': [_DIST, _RAND, _MARK, _OBST],
    'FURN': [(7, 'Is perch', 'A perch (dragons, birds)'), _DIST, _RAND, _MARK, _OBST, (28, 'Must exit to talk', ''),
             (29, 'Child can use', '')],
    'GLOB': [(6, 'Constant', 'Scripts can’t change it')],
    'IDLM': [(29, 'Child can use', '')],
    'LIGH': [_RAND, (17, 'Portal-strict', 'Lights only its own room (portals)'), _OBST],
    'MSTT': [(2, 'Never fades', ''), (8, 'Must update anims', 'Animates even when not on screen'), _HIDE, _DIST, _RAND,
             (19, 'Has currents', 'Water currents (for a water mesh)'), _OBST] + _NAV,
    'NPC_': [(29, 'Bleedout override', 'Uses its own bleedout value')],
    'SCOL': [(6, 'Has tree LOD', ''), _HIDE, _OBST] + _NAV,
    'SHOU': [(7, 'Treat spells as powers', '')],
    'SLGM': [(17, 'Can hold NPC soul', 'Takes the souls of people (a black soul gem)')],
    'STAT': [(2, 'Never fades', 'Stays drawn at any distance'), (6, 'Has tree LOD', ''), (7, 'Add-on LOD object', ''), _HIDE,
             _DIST, (17, 'Uses HD LOD texture', ''), (19, 'Has currents', 'Water currents (for a water mesh)'), _MARK, _OBST,
             (28, 'Show in world map', 'Drawn on the world map')] + _NAV,
    'TACT': [_HIDE, _RAND, (17, 'Radio station', '')],
    'TREE': [_DIST, _OBST],
    'CELL': [(17, 'Off limits', 'Trespassing here is a crime'), (19, "Can't wait", 'The player can’t wait here')],
    'WRLD': [(19, "Can't wait", 'The player can’t wait here')],
}


def base_flags_mask(tag):
    m = 0
    for b, _n, _t in BASE_FLAGS.get(tag, []):
        m |= 1 << b
    return m


def base_flags(tag, flags, changes):
    """A record's header flags with a '_rflags' change laid over (only the bits its kind shows)."""
    if not changes or changes.get('_rflags') is None:
        return flags
    m = base_flags_mask(tag)
    return (flags & ~m) | (int(changes['_rflags']) & m)

# (the CK's Destructible window on every kind whose records carry it: xEdit's wbDEST)
for _t in ('ACTI', 'AMMO', 'ARMO', 'BOOK', 'FLOR', 'FURN', 'INGR', 'KEYM', 'MISC', 'MSTT', 'NPC_', 'PROJ', 'SCRL', 'SLGM', 'TACT', 'WEAP'):
    if _t in SHOW:
        _add_fields(_t, [('DEST', 'Destruction', 'dest')])


# ---------- the per-kind gaps (CK parity, 3 Dec 2026; xEdit's wbDefinitionsTES5 dev-4.1.6 layouts) ----------
def _add_members(rtype, tag, members, flags=None):
    """Members added to a struct field the kind already shows (each once, by name); flags: {member: full flag names}
    replacing a flags member's list."""
    for n, sp in enumerate(SHOW[rtype]):
        if sp[0] == tag and not isinstance(sp[1], str):
            have = {m[0] for m in sp[1]}
            mems = list(sp[1]) + [m for m in members if m[0] not in have]
            if flags:
                mems = [tuple(m[:5]) + (flags[m[0]],) if m[0] in flags else m for m in mems]
            SHOW[rtype][n] = (sp[0], mems) + tuple(sp[2:])
            return
    raise KeyError((rtype, tag))


# books: flags, type, inventory art, the inventory description (the "teaches" union stays shown as the skill)
_add_members('BOOK', 'DATA', [('flags', '<B', 0, 'Flags', 'flags', {1: 'Teaches a skill', 2: "Can't be taken", 4: 'Teaches a spell'}),
                              ('type', '<B', 1, 'Type', 'enum', {0: 'Book or tome', 255: 'Note or scroll'})])
_add_fields('BOOK', [('INAM', 'Inventory art', 'fid'), ('CNAM', 'Inventory description', 'lstring')])
# ammunition: its flags, short name
_add_members('AMMO', 'DATA', [('flags', '<I', 4, 'Flags', 'flags', {1: 'Ignores normal weapon resistance', 2: 'Not playable', 4: 'Not a bolt'})])
_add_fields('AMMO', [('ONAM', 'Short name', 'str')])
# containers: weight, open and close sounds, every flag
_add_members('CONT', 'DATA', [('weight', '<f', 1, 'Weight', 'float')],
             flags={'flags': {1: 'Allow sounds when animating', 2: 'Respawns', 4: 'Show owner'}})
_add_fields('CONT', [('SNAM', 'Open sound', 'fid'), ('QNAM', 'Close sound', 'fid')])
# doors: every flag, random teleport destinations
_add_members('DOOR', 'FNAM', [], flags={'flags': {2: 'Automatic', 4: 'Hidden', 8: 'Minimal use', 16: 'Sliding',
                                                  32: 'Do not open in combat search'}})
_add_fields('DOOR', [('TNAM', 'Random teleport destinations', 'fids')])
# lights: near clip, flicker amplitudes, every flag, lens flare (SSE)
_add_members('LIGH', 'DATA', [('nearclip', '<f', 24, 'Near clip', 'float'), ('intensity', '<f', 32, 'Flicker intensity amplitude', 'float'),
                              ('movement', '<f', 36, 'Flicker movement amplitude', 'float')],
             flags={'flags': {1: 'Dynamic', 2: 'Can be carried', 4: 'Negative', 8: 'Flicker', 32: 'Off by default', 64: 'Flicker slow',
                              128: 'Pulse', 256: 'Pulse slow', 512: 'Spot light', 1024: 'Shadow spotlight', 2048: 'Shadow hemisphere',
                              4096: 'Shadow omnidirectional', 8192: 'Portal-strict'}})
_add_fields('LIGH', [('LNAM', 'Lens flare', 'fid')])
# furniture: its flags, active markers
_add_fields('FURN', [('FNAM', [('flags', '<H', 0, 'Flags', 'flags', {2: 'Ignored by sandbox'})]),
                     ('MNAM', [('markers', '<I', 0, 'Active markers', 'flags', dict(
                         [(1 << i, 'Sit %d' % i) for i in range(24)] +
                         [(0x2000000, 'Disables activation'), (0x4000000, 'Is perch'), (0x8000000, 'Must exit to talk'),
                          (0x10000000, 'Has lean marker'), (0x40000000, 'Has sit marker'), (0x80000000, 'Has sleep marker')]))])])
# trees: trunk, branch and leaf values
_add_fields('TREE', [('CNAM', [(k, '<f', 4 * i, l, 'float') for i, (k, l) in enumerate([
    ('trunkflex', 'Trunk flexibility'), ('branchflex', 'Branch flexibility'), ('trunkamp', 'Trunk amplitude'),
    ('frontamp', 'Front amplitude'), ('backamp', 'Back amplitude'), ('sideamp', 'Side amplitude'),
    ('frontfreq', 'Front frequency'), ('backfreq', 'Back frequency'), ('sidefreq', 'Side frequency'),
    ('leafflex', 'Leaf flexibility'), ('leafamp', 'Leaf amplitude'), ('leaffreq', 'Leaf frequency')])])])

# magic effects: the rest of DATA (152 bytes in all of the game's 1,633), the CK's Magic Effect window
_add_members('MGEF', 'DATA', [
    ('resist', '<i', 16, 'Resist value (actor value)', 'int'), ('light', '<I', 24, 'Casting light', 'fid'),
    ('taperweight', '<f', 28, 'Taper weight', 'float'), ('enchshader', '<I', 36, 'Enchant shader', 'fid'),
    ('area', '<I', 44, 'Area', 'int'), ('casttime', '<f', 48, 'Casting time', 'float'),
    ('tapercurve', '<f', 52, 'Taper curve', 'float'), ('taperdur', '<f', 56, 'Taper duration', 'float'),
    ('secondweight', '<f', 60, 'Second actor value weight', 'float'), ('secondav', '<i', 88, 'Second actor value', 'int'),
    ('impact', '<I', 100, 'Impact data set', 'fid'), ('dualart', '<I', 108, 'Dual casting art', 'fid'),
    ('dualscale', '<f', 112, 'Dual casting scale', 'float'), ('enchart', '<I', 116, 'Enchant art', 'fid'),
    ('hitvisuals', '<I', 120, 'Hit visuals', 'fid'), ('enchvisuals', '<I', 124, 'Enchant visuals', 'fid'),
    ('imad', '<I', 132, 'Image space modifier', 'fid'),
    ('soundlevel', '<I', 140, 'Casting sound level', 'enum', SOUND_LEVELS),
    ('aiscore', '<f', 144, 'Script effect AI score', 'float'), ('aidelay', '<f', 148, 'Script effect AI delay', 'float')],
    flags={'flags': {1: 'Hostile', 2: 'Recover', 4: 'Detrimental', 8: 'Snap to navmesh', 16: 'No hit event',
                     0x100: 'Dispel with keywords', 0x200: 'No duration', 0x400: 'No magnitude', 0x800: 'No area',
                     0x1000: 'FX persist', 0x4000: 'Gory visuals', 0x8000: 'Hide in UI', 0x20000: 'No recast',
                     0x200000: 'Power affects magnitude', 0x400000: 'Power affects duration', 0x4000000: 'Painless',
                     0x8000000: 'No hit effect', 0x10000000: 'No death dispel'}})
# projectiles: the rest of DATA up to 84 bytes (every one in the game has at least 84), sound level, muzzle flash model
_add_members('PROJ', 'DATA', [
    ('flags', '<H', 0, 'Flags', 'flags', {1: 'Hitscan', 2: 'Explosion', 4: 'Alt. trigger', 8: 'Muzzle flash', 0x20: 'Can be disabled',
                                         0x40: 'Can be picked up', 0x80: 'Supersonic', 0x100: 'Pins limbs',
                                         0x200: 'Pass through small transparent', 0x400: 'Disable combat aim correction', 0x800: 'Rotation'}),
    ('type', '<H', 2, 'Type', 'enum', {1: 'Missile', 2: 'Lobber', 4: 'Beam', 8: 'Flame', 16: 'Cone', 32: 'Barrier', 64: 'Arrow'}),
    ('muzzlelight', '<I', 20, 'Muzzle flash light', 'fid'), ('tracer', '<f', 24, 'Tracer chance', 'float'),
    ('proximity', '<f', 28, 'Alt. trigger proximity', 'float'), ('timer', '<f', 32, 'Alt. trigger timer', 'float'),
    ('muzzledur', '<f', 44, 'Muzzle flash duration', 'float'), ('fade', '<f', 48, 'Fade duration', 'float'),
    ('countdown', '<I', 56, 'Countdown sound', 'fid'), ('disable', '<I', 60, 'Disable sound', 'fid'),
    ('weapon', '<I', 64, 'Default weapon source', 'fid'), ('cone', '<f', 68, 'Cone spread', 'float'),
    ('collision', '<f', 72, 'Collision radius', 'float'), ('relaunch', '<f', 80, 'Relaunch interval', 'float')])
_add_fields('PROJ', [('VNAM', [('level', '<I', 0, 'Sound level', 'enum', SOUND_LEVELS)])])   # (NAM1, the muzzle flash model, is often an empty field the game keeps: left out)
# explosions: what lies in the first 40 bytes every one in the game has; its image space
_add_members('EXPL', 'DATA', [('sound2', '<I', 8, 'Sound 2', 'fid'), ('impact', '<I', 12, 'Impact data set', 'fid'),
                              ('isradius', '<f', 36, 'Image space radius', 'float')])
_add_fields('EXPL', [('MNAM', 'Image space modifier', 'fid')])
# hazards: the rest of DATA (40 bytes in all 51), its image space
_add_members('HAZD', 'DATA', [('isradius', '<f', 12, 'Image space radius', 'float'),
                              ('flags', '<I', 20, 'Flags', 'flags', {1: 'Affects player only', 2: 'Duration from the spawning spell',
                                                                    4: 'Align to impact normal', 8: 'Radius from the spawning spell',
                                                                    16: 'Drop to ground'}),
                              ('impact', '<I', 32, 'Impact data set', 'fid')])
_add_fields('HAZD', [('MNAM', 'Image space modifier', 'fid')])
# (CK parity, 1.0, 4 Dec 2026: the fields these record windows still lacked, measured over the game and DLC.)
# explosions: the rest of DATA (52 bytes in 271 of 278; three 40, three 44, one 48: a record stopping short shows
# the default and stays short unless changed, MEMBER_DEFAULT). Flags and sound level after xEdit.
_add_members('EXPL', 'DATA', [
    ('vertical', '<f', 40, 'Vertical offset ×', 'float'),
    ('xflags', '<I', 44, 'Flags', 'flags', {0x2: 'Always uses world orientation', 0x4: 'Knock down: always',
                                            0x8: 'Knock down: by formula', 0x10: 'Ignores line of sight',
                                            0x20: 'Pushes the source only', 0x40: 'Ignores image space swap',
                                            0x80: 'Chain', 0x100: 'No controller vibration'}),
    ('soundlevel', '<I', 48, 'Sound level', 'enum', {0: 'Loud', 1: 'Normal', 2: 'Silent', 3: 'Very loud'})])
MEMBER_DEFAULT.update({('EXPL', 'DATA', 'vertical'): 0.0, ('EXPL', 'DATA', 'xflags'): 0,
                       ('EXPL', 'DATA', 'soundlevel'): 1})
# projectiles: the decal and collision layer after the relaunch interval (84 and 88; form IDs, FIDS has them)
_add_members('PROJ', 'DATA', [('decal', '<I', 84, 'Decal (texture set)', 'fid'),
                              ('collision', '<I', 88, 'Collision layer', 'fid')])
MEMBER_DEFAULT.update({('PROJ', 'DATA', 'decal'): 0, ('PROJ', 'DATA', 'collision'): 0})
# texture sets: flags and decal data (DODT 36 bytes in all 59: sizes, depth, shininess, parallax, flags, colour)
_add_fields('TXST', [
    ('DNAM', [('flags', '<H', 0, 'Flags', 'flags', {1: 'No specular map', 2: 'FaceGen textures',
                                                   4: 'Has model space normal map'})]),
    ('DODT', [('minw', '<f', 0, 'Decal: least width', 'float'), ('maxw', '<f', 4, 'Decal: most width', 'float'),
              ('minh', '<f', 8, 'Decal: least height', 'float'), ('maxh', '<f', 12, 'Decal: most height', 'float'),
              ('depth', '<f', 16, 'Decal: depth', 'float'), ('shine', '<f', 20, 'Decal: shininess', 'float'),
              ('pscale', '<f', 24, 'Decal: parallax scale', 'float'), ('passes', '<B', 28, 'Decal: parallax passes', 'int'),
              ('dflags', '<B', 29, 'Decal: flags', 'flags', {1: 'Parallax', 2: 'Alpha blending', 4: 'Alpha testing',
                                                             8: 'No subtextures'}),
              ('colour', '3s', 32, 'Decal: colour', 'color')])])
# water: the noise textures and how the surface moves (NAM0 linear, NAM1 angular velocity: three floats each)
_add_fields('WATR', [
    ('NNAM', 'Noise map', 'str'), ('NAM2', 'Noise layer 1', 'str'), ('NAM3', 'Noise layer 2', 'str'),
    ('NAM4', 'Noise layer 3', 'str'),
    ('NAM0', [('x', '<f', 0, 'Linear velocity X', 'float'), ('y', '<f', 4, 'Linear velocity Y', 'float'),
              ('z', '<f', 8, 'Linear velocity Z', 'float')]),
    ('NAM1', [('x', '<f', 0, 'Angular velocity X', 'float'), ('y', '<f', 4, 'Angular velocity Y', 'float'),
              ('z', '<f', 8, 'Angular velocity Z', 'float')])])
# characters: bleedout override, far-away model and distance, geared-up weapons, sound level, inherited sounds, the
# override package lists, default package list, gift filter, attack race
_add_members('NPC_', 'ACBS', [('bleedout', '<H', 22, 'Bleedout override', 'int')])
_add_members('NPC_', 'DNAM', [('fardist', '<f', 44, 'Far-away model distance', 'float'), ('geared', '<B', 48, 'Geared-up weapons', 'int')])
_add_fields('NPC_', [('ANAM', 'Far-away model', 'fid'), ('NAM8', [('level', '<I', 0, 'Sound level', 'enum', SOUND_LEVELS)]),
                     ('CSCR', 'Inherits sounds from', 'fid'), ('ATKR', 'Attack race', 'fid'), ('GNAM', 'Gift filter', 'fid'),
                     ('DPLT', 'Default package list', 'fid'), ('SPOR', 'Spectator override package list', 'fid'),
                     ('OCOR', 'Observe dead body override package list', 'fid'), ('GWOR', 'Guard warn override package list', 'fid'),
                     ('ECOR', 'Combat override package list', 'fid')])

# books: "teaches" is a skill or a spell in the same 4 bytes, by the flags (xEdit's wbBOOKTeachesDecider): both shown
# here, the Record panel keeps the one the flags call for (recordserve.record_plain)
_add_members('BOOK', 'DATA', [('spell', '<I', 4, 'Teaches (spell)', 'fid')])

# (the form IDs in fields the Record panel now shows, for copying a record (fidmap.LAYOUTS): destruction on the ten
# item kinds that hadn't had it mapped, a light's lens flare, a door's random teleports; an independent review found
# them missing, 3 Dec 2026: such a record saved, then read back, raised "the DEST field of a MISC record")
for _t in ('AMMO', 'ARMO', 'BOOK', 'FLOR', 'INGR', 'KEYM', 'MISC', 'SCRL', 'SLGM', 'WEAP'):
    for _k, _v in (('DEST', None), ('DSTD', (8, 12)), ('DMDL', None), ('DMDT', None), ('DMDS', 'mods'), ('DSTF', None)):
        FIDS[_t].setdefault(_k, _v)
FIDS['LIGH'].setdefault('LNAM', AT0)
FIDS['DOOR'].setdefault('TNAM', AT0)

# (the Furniture window's markers: each of the mesh's furniture markers with its kind, the sides it's entered from,
# the sides switched off and its keyword; CK parity, 3 Dec 2026)
if 'FURN' in SHOW:
    _add_fields('FURN', [('FNPR', 'Markers', 'furnmarkers')])

# (a magic effect's sounds, as the CK's Magic Effect window lists them; CK parity, 3 Dec 2026)
_add_fields('MGEF', [('SNDD', 'Sounds', 'mgefsounds')])

# (a magic effect's counter effects: ESCE, one effect a field after DATA, their count in DATA; CK parity, 4 Dec 2026.
# None of the game's 2,189 effects has any, but the CK's window offers them and the game reads them)
SHOW['MGEF'].append(('ESCE', 'Counter effects', 'fids'))

# (a response's reset time: the CK's Hours Until Reset, ENAM's second u16 = hours x 2730 (measured over the game's
# 40,746: 0.5 h 4,213, 0.1 h 1,077, 1 h 391, 24 h = 65535 the most))
_add_members('INFO', 'ENAM', [('hours', '<H', 2, 'Can be said again after (hours)', 'hours')])

# (alternate textures under each model, the CK's Model Data window: CK parity, 4 Dec 2026)
for _t, _specs in SHOW.items():
    for _n in range(len(_specs) - 1, -1, -1):
        _sp = _specs[_n]
        if not isinstance(_sp[1], list) and len(_sp) > 2 and _sp[2] == 'model' and _sp[0] in MODEL_DATA:
            _alt = MODEL_DATA[_sp[0]][1]
            if not any(x[0] == _alt for x in _specs):
                _specs.insert(_n + 1, (_alt, 'Alternate textures' if _sp[0] == 'MODL' else _sp[1] + ': alternate textures', 'alttex'))

# ---------- a race's body data (CK parity, 4 Dec 2026: the Race window's Body Data, General Data and Movement tabs) ----
# Fields after NAM1 that a race holds at most once (measured over the load order's 195 races), in the order the game's
# races have them (no two races disagree): a missing one goes before the first later one, else at the end.
# (no race has both head data (NAM0) and default movements; where the game's don't say, xEdit's order)
RACE_TAIL = ['GNAM', 'NAM3', 'NAM4', 'NAM5', 'NAM7', 'ONAM', 'LNAM', 'NAME', 'MTYP', 'SPED', 'VNAM', 'QNAM', 'UNES', 'PHTN',
             'PHWT', 'WKMV', 'RNMV', 'SWMV', 'FLMV', 'SNMV', 'SPMV', 'NAM0', 'DFTM', 'DFTF', 'NAM8', 'RNAM']


def _race_insert(fields, tag, b):
    start = next((n for n, (t, _x) in enumerate(fields) if t == 'NAM1'), None)
    if start is None:
        fields.append((tag, b))
        return
    rank = RACE_TAIL.index(tag)
    for n in range(start + 1, len(fields)):
        t = fields[n][0]
        if t in RACE_TAIL and RACE_TAIL.index(t) > rank:
            fields.insert(n, (tag, b))
            return
    fields.append((tag, b))


SHOW['RACE'] += [
    ('GNAM', 'Body part data', 'fid'), ('NAM4', 'Material', 'fid'), ('NAM5', 'Impact data set', 'fid'),
    ('NAM7', 'Decapitation effect', 'fid'), ('ONAM', 'Open loot sound', 'fid'), ('LNAM', 'Close loot sound', 'fid'),
    ('UNES', 'Unarmed equip slot', 'fid'),
    ('WKMV', 'Walk', 'fid'), ('RNMV', 'Run', 'fid'), ('SWMV', 'Swim', 'fid'), ('FLMV', 'Fly', 'fid'),
    ('SNMV', 'Sneak', 'fid'), ('SPMV', 'Sprint', 'fid'),
    ('NAM8', 'Morph race', 'fid'), ('RNAM', 'Armour race', 'fid'),
]


# ---------- attack data (CK parity, 4 Dec 2026: the Race window's Attack Data tab and a character's own attacks) ------
# Measured over the game's plugins: 3,021 race and 191 character ATKD, every one 44 bytes and followed by its ATKE (the
# animation event, zero-ended text). ATKD: damage x f32, chance f32, spell u32, flags u32, attack angle f32, strike
# angle f32, stagger f32, attack type (KYWD) u32, knockdown f32, recovery time f32, stamina x f32 (xEdit's layout).
# A race keeps them before NAM1. Kind 'attacks' at path ATKD: rows {event, damage, chance, spell, flags, angle, strike,
# stagger, type, knock, recover, stamina, _n}; a row keeps the bytes it came from (_n), new rows start from zeros.
ATTACK_FLAGS = {0x1: 'Ignore weapon', 0x2: 'Bash attack', 0x4: 'Power attack', 0x8: 'Left attack', 0x10: 'Rotating attack'}
ATTACK_PARTS = [('damage', '<f', 0, 'Damage ×', 'float'), ('chance', '<f', 4, 'Chance', 'float'),
                ('spell', '<I', 8, 'Spell', 'fid'), ('flags', '<I', 12, 'Flags', 'flags'),
                ('angle', '<f', 16, 'Attack angle', 'float'), ('strike', '<f', 20, 'Strike angle', 'float'),
                ('stagger', '<f', 24, 'Stagger', 'float'), ('type', '<I', 28, 'Attack type', 'fid'),
                ('knock', '<f', 32, 'Knockdown', 'float'), ('recover', '<f', 36, 'Recovery time', 'float'),
                ('stamina', '<f', 40, 'Stamina ×', 'float')]


def _attack_span(rtype, fields):
    """(start, end) of the record's run of ATKD/ATKE pairs; an empty run where they'd go when it has none."""
    stop = next((n for n, (t, _b) in enumerate(fields) if t == 'NAM1'), len(fields)) if rtype == 'RACE' else len(fields)
    idx = [n for n in range(stop) if fields[n][0] in ('ATKD', 'ATKE')]
    if idx:
        return idx[0], idx[-1] + 1
    at = _order_at(rtype, fields[:stop], 'ATKD')
    return at, at


def _attacks_decode_rows(rtype, fields, key_of, name_of):
    s, e = _attack_span(rtype, fields)
    rows, n = [], 0
    for t, b in fields[s:e]:
        if t == 'ATKD':
            row = {'_n': n, 'event': ''}
            for name, fmt, off, _l, kind in ATTACK_PARTS:
                v = struct.unpack_from(fmt, b, off)[0] if off + 4 <= len(b) else 0
                row[name] = [key_of(v), name_of(v)] if kind == 'fid' and v else ('' if kind == 'fid' else v)
            rows.append(row)
            n += 1
        elif t == 'ATKE' and rows:
            rows[-1]['event'] = b.split(b'\0', 1)[0].decode('cp1252', 'replace')
    return rows


def _attacks_decode(rtype):
    def dec(fields, key_of, name_of, text_of):
        return [{'path': 'ATKD', 'label': 'Attacks', 'kind': 'attacks', 'value': _attacks_decode_rows(rtype, fields, key_of, name_of),
                 'parts': [[name, label, kind] for name, _f, _o, label, kind in ATTACK_PARTS],
                 'flags': [[k, v] for k, v in ATTACK_FLAGS.items()]}]
    return dec


def _attacks_apply(rtype):
    def app(fields, path, value, fid_of, text_bytes):
        fields = list(fields)
        s, e = _attack_span(rtype, fields)
        old_d, old_e = [], []
        for t, b in fields[s:e]:
            if t == 'ATKD':
                old_d.append(b)
                old_e.append(None)
            elif t == 'ATKE' and old_d:
                old_e[-1] = b
        block = []
        for row in value or []:
            src = row.get('_n')
            src = src if isinstance(src, int) and 0 <= src < len(old_d) else None
            b = bytearray(old_d[src]) if src is not None and len(old_d[src]) == 44 else bytearray(44)
            for name, fmt, off, _l, kind in ATTACK_PARTS:
                v = row.get(name, 0)
                if kind == 'fid':
                    v = v[0] if isinstance(v, list) else v
                    v = fid_of(v) if v else 0
                elif fmt.endswith('f'):
                    v = float(v or 0)
                else:
                    v = int(v or 0)
                struct.pack_into(fmt, b, off, v)
            ev = str(row.get('event', '') or '')
            eb = old_e[src] if src is not None and old_e[src] is not None and \
                old_e[src].split(b'\0', 1)[0].decode('cp1252', 'replace') == ev else ev.encode('cp1252', 'replace') + b'\0'
            block += [('ATKD', bytes(b)), ('ATKE', eb)]
        fields[s:e] = block
        return fields
    return app


# ---------- a race's skeletons (ANAM after the body's MNAM / FNAM, before NAM1) and behaviour graphs (MODL after NAM3's
# MNAM / FNAM): measured over the game's 204 races (all have both). A changed path drops the MODT hashes after it, as
# a changed model does. Paths ANAM.male / ANAM.female, NAM3.male / NAM3.female.
def _race_model_at(fields, which, sex):
    """Index of the race's skeleton (which 'ANAM') or behaviour graph ('NAM3') path field for sex, or None."""
    marker = 'MNAM' if sex == 'male' else 'FNAM'
    if which == 'ANAM':
        stop = next((n for n, (t, _b) in enumerate(fields) if t == 'NAM1'), len(fields))
        start = 0
        want = 'ANAM'
    else:
        start = next((n for n, (t, _b) in enumerate(fields) if t == 'NAM3'), None)
        if start is None:
            return None
        stop = next((n for n in range(start + 1, len(fields)) if fields[n][0] in RACE_TAIL and fields[n][0] != 'NAM3'), len(fields))
        want = 'MODL'
    seen = False
    for n in range(start, stop):
        t = fields[n][0]
        if t == marker:
            seen = True
        elif seen and t == want:
            return n
        elif seen and t in ('MNAM', 'FNAM'):
            return None
    return None


def _race_models_decode(which, label):
    def dec(fields, key_of, name_of, text_of):
        out = []
        for sex in ('male', 'female'):
            n = _race_model_at(fields, which, sex)
            if n is None:
                continue
            out.append({'path': '%s.%s' % (which, sex), 'label': '%s (%s)' % (label, sex), 'kind': 'text',
                        'value': fields[n][1].split(b'\0', 1)[0].decode('cp1252', 'replace')})
        return out
    return dec


def _race_models_apply(which):
    def app(fields, path, value, fid_of, text_bytes):
        sex = path.partition('.')[2]
        n = _race_model_at(fields, which, sex)
        if n is None:
            raise ValueError('This race has no %s for %s.' % ('skeleton' if which == 'ANAM' else 'behaviour graph', sex))
        fields = list(fields)
        nb = str(value).encode('cp1252', 'replace') + b'\0'
        if fields[n][1].split(b'\0', 1)[0] == nb[:-1]:
            return fields
        fields[n] = (fields[n][0], nb)
        if n + 1 < len(fields) and fields[n + 1][0] == 'MODT':
            del fields[n + 1]
        return fields
    return app


# ---------- a static's distant models (CK parity, 6 Dec 2026: the Static window's LOD models): MNAM is four paths
# under meshes, 260 bytes each, zero-padded (the levels the game draws far off: 4, 8, 16, 32), as every one of the
# game's statics with distant models keeps it (MountainCliff01: LOD\Mountains\MountainCliff01_LOD_0L.nif, _1, _2, '').
# a swamp world's overgrown mountains needed theirs in a mossy stone: the copies kept the game's grey ones.
STAT_LOD_LEVELS = (4, 8, 16, 32)


def _stat_lod_paths(fields):
    b = next((b for t, b in fields if t == 'MNAM'), b'')
    return [b[k * 260:(k + 1) * 260].split(b'\0', 1)[0].decode('cp1252', 'replace') if len(b) >= (k + 1) * 260 else ''
            for k in range(4)]


def _stat_lod_decode(fields, key_of, name_of, text_of):
    return [{'path': 'MNAM.%d' % lv, 'label': 'Distant model, level %d' % lv, 'kind': 'model', 'value': p}
            for lv, p in zip(STAT_LOD_LEVELS, _stat_lod_paths(fields))]


def _stat_lod_apply(fields, path, value, fid_of, text_bytes):
    lv = int(path.partition('.')[2] or 0)
    if lv not in STAT_LOD_LEVELS:
        raise ValueError('A static\'s distant models are levels 4, 8, 16 and 32.')
    to = value.get('path', '') if isinstance(value, dict) else (value or '')
    to = str(to).replace('/', '\\').strip()
    if to.lower().startswith('meshes\\'):
        to = to[7:]
    if len(to.encode('cp1252', 'replace')) > 259:
        raise ValueError('A distant model\'s path holds 259 letters at most.')
    paths = _stat_lod_paths(fields)
    k = STAT_LOD_LEVELS.index(lv)
    if paths[k] == to:
        return fields                       # (the same path laid back: the field byte for byte, the game's often
                                            # carry leftover bytes after a path's end, ICLOD.nif's among them)
    paths[k] = to
    old = next((b for t, b in fields if t == 'MNAM'), b'')
    old = old.ljust(1040, b'\0')[:1040]
    at = next((n for n, (t, _b) in enumerate(fields) if t == 'MNAM'), None)
    fields = [(t, b) for t, b in fields if t != 'MNAM']
    if any(paths):
        b = old[:k * 260] + to.encode('cp1252', 'replace').ljust(260, b'\0') + old[(k + 1) * 260:]
        if at is None:
            at = next((n + 1 for n in range(len(fields) - 1, -1, -1)
                       if fields[n][0] in ('DNAM', 'MODS', 'MODT', 'MODL')), len(fields))
        fields.insert(at, ('MNAM', b))
    return fields


SHOW['STAT'] += [('MNAM', 'Distant models', 'custom', _stat_lod_decode, _stat_lod_apply)]


SHOW['RACE'] += [
    ('ANAM', 'Skeleton', 'custom', _race_models_decode('ANAM', 'Skeleton'), _race_models_apply('ANAM')),
    ('NAM3', 'Behaviour graph', 'custom', _race_models_decode('NAM3', 'Behaviour graph'), _race_models_apply('NAM3')),
    ('QNAM', 'Equipment slots', 'fids'),
    ('ATKD', 'Attacks', 'custom', _attacks_decode('RACE'), _attacks_apply('RACE')),
]
SHOW['NPC_'] += [('ATKD', 'Attacks', 'custom', _attacks_decode('NPC_'), _attacks_apply('NPC_'))]
ONE_EACH_IN.add(('RACE', 'QNAM'))


# ---------- a race's biped object names (CK parity, 4 Dec 2026: the Race window's Biped Object Names): 32 NAME fields
# after LNAM, one a body slot 30..61 in order (all 204 of the game's races have 32; most are empty, the human races'
# slot 32 says BODY). Paths NAME.0 .. NAME.31.
BIPED_SLOTS = {30: 'Head', 31: 'Hair', 32: 'Body', 33: 'Hands', 34: 'Forearms', 35: 'Amulet', 36: 'Ring', 37: 'Feet',
               38: 'Calves', 39: 'Shield', 40: 'Tail', 41: 'Long hair', 42: 'Circlet', 43: 'Ears',
               50: 'Decapitated head', 51: 'Decapitation', 61: 'FX01'}


def _biped_names_at(fields):
    stop = next((n for n, (t, _b) in enumerate(fields) if t == 'NAM1'), None)
    return [n for n, (t, _b) in enumerate(fields) if t == 'NAME' and stop is not None and n > stop]


def _biped_names_decode(fields, key_of, name_of, text_of):
    out = []
    for k, n in enumerate(_biped_names_at(fields)[:32]):
        slot = 30 + k
        out.append({'path': 'NAME.%d' % k, 'label': 'Slot %d%s' % (slot, ' (%s)' % BIPED_SLOTS[slot] if slot in BIPED_SLOTS else ''),
                    'kind': 'text', 'value': fields[n][1].split(b'\0', 1)[0].decode('cp1252', 'replace')})
    return out


def _biped_names_apply(fields, path, value, fid_of, text_bytes):
    k = path.partition('.')[2]
    at = _biped_names_at(fields)
    if not k.isdigit() or int(k) >= len(at):
        raise ValueError('This race has no biped object name %s.' % k)
    fields = list(fields)
    n = at[int(k)]
    nb = str(value or '').encode('cp1252', 'replace') + b'\0'
    if fields[n][1].split(b'\0', 1)[0] != nb[:-1]:
        fields[n] = ('NAME', nb)
    return fields


SHOW['RACE'].append(('NAME', 'Biped object names', 'custom', _biped_names_decode, _biped_names_apply))
