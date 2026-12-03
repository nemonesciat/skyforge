Scriptname SkyforgeStages1 extends Quest Hidden
{Made by Skyforge for Changes over time: a place that changes in stages, the game's own way (each span of stages
a marker, the things of that span its enable children). Stage 0 is the place as the plugin leaves it; stage i + 1
comes on its cue: Kinds 1, when a quest has done a stage; 2, some game days after the stage before. With Away, it
waits until the place isn't loaded round the player, so nothing changes before their eyes. Never edit this script:
every mod made with Skyforge ships the same file. A change of behaviour is a new script with a new name.}

ObjectReference[] Property Markers Auto
{one a span of stages: enabled from stage From until stage Until (-1: for good)}
Int[] Property From Auto
Int[] Property Until Auto
Int[] Property Kinds Auto
{each stage's cue: 1 a quest has done a stage, 2 days after the stage before}
Quest[] Property Quests Auto
Int[] Property QuestStages Auto
Float[] Property Days Auto
Bool[] Property Away Auto
{wait until the player is away from the place}
String Property Change Auto
{the change as Skyforge shows it (JSON), so the plugin carries it: not used in the game}
Int Property Reached = 0 Auto Hidden
Float Property ReachedAt = 0.0 Auto Hidden

Event OnInit()
	ReachedAt = Utility.GetCurrentGameTime()
	RegisterForSingleUpdateGameTime(0.5)
EndEvent

Event OnUpdateGameTime()
	Advance()
	If Reached < Kinds.Length
		RegisterForSingleUpdateGameTime(1.0)
	EndIf
EndEvent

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
