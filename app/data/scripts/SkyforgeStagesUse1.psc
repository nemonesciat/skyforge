Scriptname SkyforgeStagesUse1 extends ObjectReference Hidden
{Made by Skyforge for Changes over time: on a thing the player uses to bring a stage (cue 4). Never edit this
script: every mod made with Skyforge ships the same file.}

Quest Property Change Auto
{the change's quest (SkyforgeStages1)}

Event OnActivate(ObjectReference akActionRef)
	If akActionRef == Game.GetPlayer() && Change
		(Change as SkyforgeStages1).Used(Self)
	EndIf
EndEvent
