"""Quest stage fragments in the Creation Kit's own format: one script per quest, QF_<editor ID>_<form ID>, extending
Quest, whose generated part sits between ';BEGIN FRAGMENT CODE' and ';END FRAGMENT CODE':

    ;BEGIN FRAGMENT CODE - Do not edit anything between this and the end comment
    ;NEXT FRAGMENT INDEX 3
    Scriptname QF_MyQuest_0100ABCD Extends Quest Hidden

    ;BEGIN ALIAS PROPERTY Lydia                      (one an alias, rewritten from the quest's aliases)
    ;ALIAS PROPERTY TYPE referencealias
    referencealias Property Alias_Lydia Auto
    ;END ALIAS PROPERTY

    ;BEGIN FRAGMENT Fragment_1                       (one a stage's log entry)
    Function Fragment_1()
    ;BEGIN AUTOCAST TYPE …                           (kept as it was, when there is one)
    ;END AUTOCAST
    ;BEGIN CODE
    <the code>
    ;END CODE
    EndFunction
    ;END FRAGMENT

    ;END FRAGMENT CODE - Do not edit anything between this and the begin comment
    <the script's own properties and functions, kept as they are>
"""
import re

BEGIN = ';BEGIN FRAGMENT CODE - Do not edit anything between this and the end comment'
END = ';END FRAGMENT CODE - Do not edit anything between this and the begin comment'
FRAG = re.compile(r';BEGIN FRAGMENT (\w+)\s*\n(.*?)\n;END FRAGMENT\b', re.S)
CODE = re.compile(r'(;BEGIN CODE[ \t]*\n)(.*?)(\n?;END CODE)', re.S)
NEXT = re.compile(r';NEXT FRAGMENT INDEX (\d+)')


def script_name(edid, fid_low=None):
    """The CK's name for a quest's fragment script: QF_ + the editor ID (cut to 26) + _ + its form ID."""
    base = 'QF_' + re.sub(r'\W', '_', edid)[:26]
    return base + ('_%08X' % fid_low if fid_low is not None else '')


def parse(text):
    """{'fragments': {function: {'code', 'block'}}, 'next': n, 'tail': text after the generated part}."""
    text = text.replace('\r\n', '\n')
    out = {'fragments': {}, 'next': 1, 'tail': ''}
    m = NEXT.search(text)
    if m:
        out['next'] = int(m.group(1))
    gen, _, tail = text.partition(END)
    out['tail'] = tail
    for f in FRAG.finditer(gen):
        block = f.group(2)
        c = CODE.search(block)
        out['fragments'][f.group(1)] = {'code': c.group(2) if c else '', 'block': block}
        n = re.match(r'Fragment_(\d+)$', f.group(1))
        if n:
            out['next'] = max(out['next'], int(n.group(1)) + 1)
    return out


def _fragment(name, code, block=None):
    code = code.replace('\r\n', '\n').rstrip('\n')
    if block and CODE.search(block):
        body = CODE.sub(lambda m: m.group(1) + code + m.group(3), block, count=1)
    else:
        body = 'Function %s()\n;BEGIN CODE\n%s\n;END CODE\nEndFunction' % (name, code)
    return ';BEGIN FRAGMENT %s\n%s\n;END FRAGMENT\n' % (name, body)


def build(name, aliases, fragments, nxt, tail='', old=None):
    """The whole script: name, the quest's aliases [(alias name, is location)], fragments {function: code} (in
    order), the next fragment index, the tail kept from before; old = parse() of the old one (blocks kept)."""
    old = old or {'fragments': {}}
    out = [BEGIN, ';NEXT FRAGMENT INDEX %d' % nxt, 'Scriptname %s Extends Quest Hidden' % name, '']
    for a, loc in aliases:
        kind = 'locationalias' if loc else 'referencealias'
        out += [';BEGIN ALIAS PROPERTY %s' % a, ';ALIAS PROPERTY TYPE %s' % kind,
                '%s Property %s Auto' % (kind, alias_property(a)), ';END ALIAS PROPERTY', '']
    for fn, code in fragments.items():
        out.append(_fragment(fn, code, (old['fragments'].get(fn) or {}).get('block')))
    out.append(END)
    text = '\n'.join(out)
    return text + (tail if tail.strip() else '\n')


def build_info(name, fragments, nxt, tail='', old=None):
    """A response's fragment script, the CK's way: extends TopicInfo, each fragment given the speaker
    (akSpeakerRef, and akSpeaker as an Actor)."""
    old = old or {'fragments': {}}
    out = [BEGIN, ';NEXT FRAGMENT INDEX %d' % nxt, 'Scriptname %s Extends TopicInfo Hidden' % name, '']
    for fn, code in fragments.items():
        block = (old['fragments'].get(fn) or {}).get('block')
        if not (block and CODE.search(block)):
            block = ('Function %s(ObjectReference akSpeakerRef)\nActor akSpeaker = akSpeakerRef as Actor\n'
                     ';BEGIN CODE\n\n;END CODE\nEndFunction' % fn)
        out.append(_fragment(fn, code, block))
    out.append(END)
    text = '\n'.join(out)
    return text + (tail if tail.strip() else '\n')


def perk_script_name(edid, fid_low=None):
    """The CK's name for a perk's fragment script: PRKF_ + the editor ID (cut to 23) + _ + its form ID."""
    base = 'PRKF_' + re.sub(r'\W', '_', edid)[:23]
    return base + ('_%08X' % fid_low if fid_low is not None else '')


def build_perk(name, fragments, nxt, tail='', old=None):
    """A perk's fragment script, the CK's way: extends Perk, each fragment (an Activate entry point's) given what
    was activated and who did it (akTargetRef, akActor)."""
    old = old or {'fragments': {}}
    out = [BEGIN, ';NEXT FRAGMENT INDEX %d' % nxt, 'Scriptname %s Extends Perk Hidden' % name, '']
    for fn, code in fragments.items():
        block = (old['fragments'].get(fn) or {}).get('block')
        if not (block and CODE.search(block)):
            block = 'Function %s(ObjectReference akTargetRef, Actor akActor)\n;BEGIN CODE\n\n;END CODE\nEndFunction' % fn
        out.append(_fragment(fn, code, block))
    out.append(END)
    text = '\n'.join(out)
    return text + (tail if tail.strip() else '\n')


def alias_property(alias_name):
    return 'Alias_' + re.sub(r'\W', '_', alias_name)


def _build_kind(name, extends, header, fragments, nxt, tail='', old=None):
    """A fragment script of another kind, the CK's way: extends <extends>, each new fragment's function opened by
    header % its name (its parameters, and any lines before ;BEGIN CODE)."""
    old = old or {'fragments': {}}
    out = [BEGIN, ';NEXT FRAGMENT INDEX %d' % nxt, 'Scriptname %s Extends %s Hidden' % (name, extends), '']
    for fn, code in fragments.items():
        block = (old['fragments'].get(fn) or {}).get('block')
        if not (block and CODE.search(block)):
            block = (header % fn) + '\n;BEGIN CODE\n\n;END CODE\nEndFunction'
        out.append(_fragment(fn, code, block))
    out.append(END)
    text = '\n'.join(out)
    return text + (tail if tail.strip() else '\n')


def package_script_name(edid, fid_low=None):
    """The CK's name for an AI package's fragment script: PF_ + the editor ID (cut to 26) + _ + its form ID."""
    base = 'PF_' + re.sub(r'\W', '_', edid)[:26]
    return base + ('_%08X' % fid_low if fid_low is not None else '')


def build_package(name, fragments, nxt, tail='', old=None):
    """A package's fragment script (On Begin / On End / On Change), as the game's 356 PF_ ones: extends Package,
    each fragment given the actor running it (akActor)."""
    return _build_kind(name, 'Package', 'Function %s(Actor akActor)', fragments, nxt, tail, old)


def scene_script_name(edid, fid_low=None):
    """The CK's name for a scene's fragment script: SF_ + the editor ID (cut to 26) + _ + its form ID."""
    base = 'SF_' + re.sub(r'\W', '_', edid)[:26]
    return base + ('_%08X' % fid_low if fid_low is not None else '')


def build_scene(name, fragments, nxt, tail='', old=None):
    """A scene's fragment script (the scene's Begin / End, each phase's start / end), as the game's 588 SF_ ones:
    extends Scene, fragments take nothing (the scene is Self; its quest GetOwningQuest())."""
    return _build_kind(name, 'Scene', 'Function %s()', fragments, nxt, tail, old)
