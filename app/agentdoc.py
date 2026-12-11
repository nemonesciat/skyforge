"""The agent tools page (web/docs/agent-tools.md), made from the tools themselves (mcpserver.TOOLS), so it lists every
tool a coding agent has, as the code has it: what each does, what it takes, whether it changes anything.

    py -3 app/agentdoc.py        writes the page again

tests/agentdoc_tests.py fails when the page and the tools differ (a tool added, renamed or described anew)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.join(HERE, 'web', 'docs', 'agent-tools.md')
ISSUES = 'https://github.com/nemonesciat/skyforge/issues'

# (the page's sections, in the order an agent meets them; a tool not named here goes under "More")
GROUPS = [
    ('Start and look round', ['skyforge_status', 'find_places', 'open_place', 'look_around', 'list_changes',
                              'show_user', 'tell_user']),
    ('Records', ['search_records', 'get_record', 'new_record', 'edit_record']),
    ('Placing things', ['place_objects', 'move_objects', 'delete_objects', 'thing_properties', 'set_thing_properties',
                        'furnish_room', 'dress_thing']),
    ('Places and buildings', ['new_interior', 'link_doors', 'door_outside', 'build_house', 'build_dungeon',
                              'build_outside', 'new_building', 'build_homestead', 'build_temple', 'copy_layout', 'remove_building', 'place_map_marker']),
    ('Land, roads and whole worlds', ['where_is', 'ground_at', 'shape_land', 'flatten_ground', 'lay_road', 'shape_path',
                                      'ramp_ground', 'ease_road',
                                      'new_world_from_heightmap', 'dress_world', 'world_checklist']),
    ('Navmesh', ['generate_navmesh', 'navmesh_world']),
    ('Quests and dialogue', ['quest_flow', 'set_quest_flow', 'person_dialogue', 'add_dialogue', 'edit_dialogue_line']),
    ('Scripts', ['list_scripts', 'read_script', 'write_script', 'get_attached_scripts', 'set_attached_scripts']),
    ('Your own assets and voices', ['import_model', 'game_texture', 'import_texture', 'import_sound', 'voice_line']),
    ('Checking the work', ['plan_picture', 'check_placed', 'check_interior', 'check_plugin']),
    ('Taking back and saving', ['undo_last_change', 'ask_user_to_save']),
    ('Everything else in the window', ['skyforge_api_routes', 'skyforge_api']),
]

INTRO = """# Agent tools: everything a coding agent can do

This page lists every tool Skyforge gives a coding agent (Claude Code, a model on your own PC, anything that speaks
MCP), made from the tools themselves, so it's always the current list. How to connect one: **Making a mod with a
coding agent**.

Each tool says whether it only **reads** or **changes** your unsaved edits. Every change is one Undo, labelled with the
agent's name, and shows in the Changes panel. No tool can save, start the game, change the load order or Skyrim's
settings: when the agent is done, Skyforge asks you to save.

**Ideas for more tools?** Something you'd want an agent to do that none of these covers, or a tool that should take
more: [open an issue on GitHub](%s) or say so in the Discord's ideas channel.
""" % ISSUES


def _clean(text):
    # (the help pages read * as italics: a literal one stays a word)
    return ' '.join(str(text).replace('*', '(star)').split())


KINDS = {'string': 'text', 'number': 'a number', 'integer': 'a whole number', 'boolean': 'yes or no',
         'array': 'a list', 'object': 'fields'}


def _takes(schema):
    props = schema.get('properties') or {}
    need = set(schema.get('required') or ())
    parts = []
    for name, p in props.items():
        d = _clean(p.get('description') or '').rstrip('.')
        kind = KINDS.get(p.get('type'), 'one of several' if 'anyOf' in p or 'oneOf' in p else '')
        head = '`%s`' % name
        tags = [t for t in ('needed' if name in need else '', '' if d else kind) if t]
        if tags:
            head += ' (%s)' % ', '.join(tags)
        parts.append(head + (': ' + d if d else ''))
    return parts


def render(tools=None):
    if tools is None:
        import mcpserver
        tools = mcpserver.TOOLS
    by = {t['name']: t for t in tools}
    out = [INTRO.rstrip(), '', '%d tools.' % len(tools), '']
    placed = set()
    groups = [(title, [n for n in names if n in by]) for title, names in GROUPS]
    rest = [t['name'] for t in tools if not any(t['name'] in names for _t, names in GROUPS)]
    if rest:
        groups.append(('More', rest))
    for title, names in groups:
        if not names:
            continue
        out += ['## ' + title, '']
        for n in names:
            t = by[n]
            placed.add(n)
            ro = (t.get('annotations') or {}).get('readOnlyHint')
            out.append('- **%s** (`%s`, %s): %s' % (_clean(t.get('title') or n), n, 'reads' if ro else 'changes',
                                                    _clean(t.get('description') or '')))
            takes = _takes(t.get('inputSchema') or {})
            if takes:
                out.append('  Takes: ' + '; '.join(takes) + '.')
        out.append('')
    return '\n'.join(out).rstrip() + '\n'


def write():
    text = render()
    with open(PAGE, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(text)
    return PAGE


if __name__ == '__main__':
    sys.path.insert(0, HERE)
    print(write())
