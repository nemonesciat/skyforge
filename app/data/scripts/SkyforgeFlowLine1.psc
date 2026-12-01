Scriptname SkyforgeFlowLine1 extends TopicInfo Hidden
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
