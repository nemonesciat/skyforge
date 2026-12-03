Scriptname SkyforgeStages1 extends Quest Hidden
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
