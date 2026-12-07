"""Skyforge's two helper scripts for the quest flow (questflow.py), and how they're made.

The owner, 1 Dec 2026: ship them, so a quest made in the flow needs no Creation Kit on the user's PC. Every action
of every step is data in the scripts' properties (which item, how many, which objective), written into the plugin
as attached scripts are; the compiled .pex are made once here (build(), with the CK's compiler) and shipped in
app/data/scripts; Save copies them beside the plugin's other scripts and Get ready to share packs them.

The names carry a version (…1) and never change once shipped: two mods made with Skyforge then hold the same file,
byte for byte, so neither breaks the other. A change of behaviour is a new script (…2), never an edit of …1.

SkyforgeFlowQuest1 (on the quest; the stage fragments): Fragment_<k> runs step k's actions, the rows of the
parallel arrays Steps / Kinds / Numbers / Things whose Steps value is k. Papyrus arrays hold at most 128, so a
quest holds at most 128 actions and STEPS steps.
SkyforgeFlowLine1 (on a line of dialogue; its end fragment): takes / gives an item, then sets a stage."""
import os
import shutil
import tempfile
import zipfile

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'scripts')
QUEST, LINE = 'SkyforgeFlowQuest1', 'SkyforgeFlowLine1'
STAGES = 'SkyforgeStages1'          # (Changes over time, changeserve.py: a place that changes in stages)
STAGES_USE = 'SkyforgeStagesUse1'   # (on a thing the player uses to bring a stage)
BLOCKS = ('SkyforgeBlocksRef1', 'SkyforgeBlocksActor1', 'SkyforgeBlocksAlias1', 'SkyforgeBlocksEffect1')  # (blocks.py)
NAMES = (QUEST, LINE, STAGES, STAGES_USE) + BLOCKS
STEPS = 100
MAX_ACTIONS = 128
# what an action row does (Kinds); the page's Then list
KINDS = {'objective': 1, 'objective_done': 2, 'objective_failed': 3, 'give': 4, 'take': 5, 'enable': 6,
         'disable': 7, 'stage': 8, 'friendship': 9, 'start_quest': 10, 'scene': 11, 'stop': 12}


def quest_source():
    head = '''Scriptname %s extends Quest Hidden
{Made by Skyforge for its quest flow: what each step does, as data in the properties below. Never edit this
script: every mod made with Skyforge ships the same file. A change of behaviour is a new script with a new name.}

Int[] Property Steps Auto
{the step each action belongs to (the fragment that runs it)}
Int[] Property Kinds Auto
{1 show objective, 2 objective done, 3 objective failed, 4 give, 5 take, 6 enable, 7 disable, 8 set stage,
9 friendship, 10 start a quest, 11 start a scene, 12 stop this quest}
Int[] Property Numbers Auto
{the objective, how many, the stage or the relationship rank}
Form[] Property Things Auto
{the item, the placed thing, the person, the quest or the scene}
String Property Flow Auto
{the flow as Skyforge shows it (JSON), so the plugin carries it: not used in the game}

Function RunStep(Int aiStep)
	Actor player = Game.GetPlayer()
	Int i = 0
	While i < Kinds.Length
		If Steps[i] == aiStep
			Int k = Kinds[i]
			Int n = Numbers[i]
			Form what = Things[i]
			If k == 1
				SetObjectiveDisplayed(n)
			ElseIf k == 2
				SetObjectiveCompleted(n)
			ElseIf k == 3
				SetObjectiveFailed(n)
			ElseIf k == 4 && what
				player.AddItem(what, n)
			ElseIf k == 5 && what
				player.RemoveItem(what, n)
			ElseIf k == 6 && what
				(what as ObjectReference).Enable()
			ElseIf k == 7 && what
				(what as ObjectReference).Disable()
			ElseIf k == 8
				SetStage(n)
			ElseIf k == 9 && what
				(what as Actor).SetRelationshipRank(player, n)
			ElseIf k == 10 && what
				(what as Quest).Start()
			ElseIf k == 11 && what
				(what as Scene).Start()
			ElseIf k == 12
				Stop()
			EndIf
		EndIf
		i += 1
	EndWhile
EndFunction
''' % QUEST
    frags = ''.join('\nFunction Fragment_%d()\n\tRunStep(%d)\nEndFunction\n' % (k, k) for k in range(STEPS))
    return head + frags


def line_source():
    return '''Scriptname %s extends TopicInfo Hidden
{Made by Skyforge for its quest flow: a line that takes or gives an item and moves the quest on. Never edit this
script: every mod made with Skyforge ships the same file.}

Int Property StageToSet = -1 Auto
Form Property TakeItem Auto
Int Property TakeCount = 1 Auto
Form Property GiveItem Auto
Int Property GiveCount = 1 Auto

Function Fragment_0(ObjectReference akSpeakerRef)
	Actor akSpeaker = akSpeakerRef as Actor
	Actor player = Game.GetPlayer()
	If TakeItem
		player.RemoveItem(TakeItem, TakeCount, False, akSpeaker)
	EndIf
	If GiveItem
		player.AddItem(GiveItem, GiveCount)
	EndIf
	If StageToSet >= 0
		GetOwningQuest().SetStage(StageToSet)
	EndIf
EndFunction
''' % LINE


def stages_source():
    return '''Scriptname %s extends Quest Hidden
{Made by Skyforge for Changes over time: a place that changes in stages, the game's own way (each span of stages
a marker, the things of that span its enable children). Stage 0 is the place as the plugin leaves it; stage i + 1
comes on its cue: Kinds 1, when a quest has done a stage; 2, some game days after the stage before; 3, when the
player comes within Radius of Things[i]; 4, when the player uses Things[i] (SkyforgeStagesUse1 on it). With Away, a
stage waits until the place isn't loaded round the player, so nothing changes before their eyes. Never edit this
script: every mod made with Skyforge ships the same file. A change of behaviour is a new script with a new name.}

ObjectReference[] Property Markers Auto
{one a span of stages: enabled from stage From until stage Until (-1: for good)}
Int[] Property From Auto
Int[] Property Until Auto
Int[] Property Kinds Auto
{each stage's cue: 1 a quest has done a stage, 2 days after the stage before, 3 the player comes near, 4 the player uses}
Quest[] Property Quests Auto
Int[] Property QuestStages Auto
Float[] Property Days Auto
Bool[] Property Away Auto
{wait until the player is away from the place}
ObjectReference[] Property Things Auto
{what the player comes near or uses (cues 3 and 4)}
Float[] Property Radius Auto
{how near (cue 3), in game units}
String Property Change Auto
{the change as Skyforge shows it (JSON), so the plugin carries it: not used in the game}
Int Property Reached = 0 Auto Hidden
Float Property ReachedAt = 0.0 Auto Hidden
Bool[] WasUsed

Event OnInit()
	ReachedAt = Utility.GetCurrentGameTime()
	WasUsed = new Bool[128]
	Schedule()
EndEvent

Event OnUpdateGameTime()
	Advance()
	Schedule()
EndEvent

Event OnUpdate()
	Advance()
	Schedule()
EndEvent

Function Schedule()
{checked every game hour; every real second while the next stage waits for the player to come near}
	If Reached < Kinds.Length
		If Kinds[Reached] == 3
			RegisterForSingleUpdate(1.0)
		Else
			RegisterForSingleUpdateGameTime(1.0)
		EndIf
	EndIf
EndFunction

Function Used(ObjectReference akThing)
{SkyforgeStagesUse1 calls this when the player uses one of the Things}
	Int i = 0
	While i < Things.Length
		If Things[i] == akThing
			WasUsed[i] = True
		EndIf
		i += 1
	EndWhile
	Advance()
	Schedule()
EndFunction

Function Advance()
	While Reached < Kinds.Length && Due(Reached) && (!Away[Reached] || PlayerAway())
		Reached += 1
		ReachedAt = Utility.GetCurrentGameTime()
		Debug.Trace("Skyforge changes over time: " + Self + " reached stage " + Reached)
		Show()
	EndWhile
EndFunction

Bool Function Due(Int i)
	If Kinds[i] == 1
		Return Quests[i] && Quests[i].IsStageDone(QuestStages[i])
	ElseIf Kinds[i] == 2
		Return Utility.GetCurrentGameTime() - ReachedAt >= Days[i]
	ElseIf Kinds[i] == 3
		Return Things[i] && Game.GetPlayer().GetDistance(Things[i]) <= Radius[i]
	ElseIf Kinds[i] == 4
		Return WasUsed && WasUsed[i]
	EndIf
	Return True
EndFunction

Bool Function PlayerAway()
	Int i = 0
	While i < Markers.Length
		If Markers[i]
			Cell c = Markers[i].GetParentCell()
			If c && c.IsAttached()
				Return False
			EndIf
		EndIf
		i += 1
	EndWhile
	Return True
EndFunction

Function Show()
	Int i = 0
	While i < Markers.Length
		If Markers[i]
			Bool want = Reached >= From[i] && (Until[i] < 0 || Reached < Until[i])
			Debug.Trace("Skyforge changes over time: marker " + Markers[i] + " in " + Markers[i].GetParentCell() + " disabled " + Markers[i].IsDisabled() + ", wanted " + want)
			If want && Markers[i].IsDisabled()
				Markers[i].Enable()
			ElseIf !want && !Markers[i].IsDisabled()
				Markers[i].Disable()
			EndIf
		EndIf
		i += 1
	EndWhile
EndFunction
''' % STAGES


def stages_use_source():
    return '''Scriptname %s extends ObjectReference Hidden
{Made by Skyforge for Changes over time: on a thing the player uses to bring a stage (cue 4). Never edit this
script: every mod made with Skyforge ships the same file.}

Quest Property Change Auto
{the change's quest (SkyforgeStages1)}

Event OnActivate(ObjectReference akActionRef)
	If akActionRef == Game.GetPlayer() && Change
		(Change as %s).Used(Self)
	EndIf
EndEvent
''' % (STAGES_USE, STAGES)


def shipped():
    """{name: (pex path, psc path)} of the shipped scripts; a name missing when it wasn't built."""
    out = {}
    for n in NAMES:
        pex, psc = os.path.join(HERE, n + '.pex'), os.path.join(HERE, n + '.psc')
        if os.path.isfile(pex):
            out[n] = (pex, psc)
    return out


def build(data_dir):
    """Compile both into app/data/scripts with the CK's compiler (development only: the game's sources read out of
    Scripts.zip into a temp folder, nothing written into the game)."""
    import hostos
    import scripts
    tmp = tempfile.mkdtemp(prefix='skyforge-flow-')
    try:
        src = os.path.join(tmp, 'src')
        os.makedirs(src)
        with zipfile.ZipFile(hostos.ci_join(data_dir, 'Scripts.zip')) as z:
            for n in z.namelist():
                if n.lower().endswith(('.psc', '.flg')):
                    z.extract(n, tmp)
        game_src = next(os.path.join(r, '') for r, _d, fs in os.walk(tmp) if 'TESV_Papyrus_Flags.flg' in fs)
        os.makedirs(HERE, exist_ok=True)
        got = {}
        for name, text in ((QUEST, quest_source()), (LINE, line_source()), (STAGES, stages_source()), (STAGES_USE, stages_use_source())):
            with open(os.path.join(src, name + '.psc'), 'w', encoding='latin-1', newline='\r\n') as f:
                f.write(text)
            r = scripts.compile(name, data_dir, extra_imports=[src, game_src], out_dir=os.path.join(tmp, 'out'))
            if not r['ok']:
                raise RuntimeError('%s: %s' % (name, r['errors'] or r['log'][-800:]))
            with open(r['pex'], 'rb') as f:
                pex = scripts.anonymous(f.read(), when=0)      # (no maker's names, no time: the same bytes every build)
            with open(os.path.join(HERE, name + '.pex'), 'wb') as f:
                f.write(pex)
            shutil.copyfile(os.path.join(src, name + '.psc'), os.path.join(HERE, name + '.psc'))
            got[name] = os.path.getsize(os.path.join(HERE, name + '.pex'))
        return got
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    import gamedata
    print(build(gamedata.GameData().data_dir))
