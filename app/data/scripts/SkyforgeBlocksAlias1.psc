Scriptname SkyforgeBlocksAlias1 extends ReferenceAlias Hidden
{Made by Skyforge for Blocks: runs the blocks laid out in the properties below. Never edit this script:
every mod made with Skyforge ships the same file. A change of behaviour is a new script with a new name.}

Int[] Property Ops Auto
Int[] Property Jumps Auto
Bool[] Property Nots Auto
Int[] Property Cmps Auto
Int[] Property IntA Auto
Int[] Property IntB Auto
Int[] Property Kind1 Auto
Int[] Property Kind2 Auto
Float[] Property Num Auto
Form[] Property Form1 Auto
Form[] Property Form2 Auto
Form[] Property Form3 Auto
String[] Property Text Auto
Int[] Property EvCode Auto
Int[] Property EvWho Auto
Form[] Property EvWhoThing Auto
Int[] Property EvOften Auto
Int[] Property EvTimes Auto
Int[] Property EvAfter Auto
Bool[] Property EvSingle Auto
Int[] Property EvStart Auto
Float[] Property EvSecs Auto
String Property Blocks Auto
{the blocks as Skyforge shows them (JSON): not used in the game}

Int[] Fired
Bool[] Busy

ObjectReference Function Me()
	Return GetReference()
EndFunction

Event OnActivate(ObjectReference akActionRef)
	Handle(1, akActionRef)
EndEvent

Event OnTriggerEnter(ObjectReference akActionRef)
	Handle(2, akActionRef)
EndEvent

Event OnTriggerLeave(ObjectReference akActionRef)
	Handle(3, akActionRef)
EndEvent

Event OnLoad()
	Handle(4, None)
EndEvent

Event OnUnload()
	Handle(5, None)
EndEvent

Event OnCellAttach()
	Handle(6, None)
EndEvent

Event OnHit(ObjectReference akAggressor, Form akSource, Projectile akProjectile, Bool abPowerAttack, Bool abSneakAttack, Bool abBashAttack, Bool abHitBlocked)
	Handle(7, akAggressor)
EndEvent

Event OnOpen(ObjectReference akActionRef)
	Handle(8, akActionRef)
EndEvent

Event OnClose(ObjectReference akActionRef)
	Handle(9, akActionRef)
EndEvent

Event OnRead()
	Handle(10, Game.GetPlayer())
EndEvent

Event OnContainerChanged(ObjectReference akNewContainer, ObjectReference akOldContainer)
	If akNewContainer
		Handle(11, akNewContainer)
	EndIf
EndEvent

Event OnItemAdded(Form akBaseItem, Int aiItemCount, ObjectReference akItemReference, ObjectReference akSourceContainer)
	Handle(12, akSourceContainer)
EndEvent

Event OnItemRemoved(Form akBaseItem, Int aiItemCount, ObjectReference akItemReference, ObjectReference akDestContainer)
	Handle(13, akDestContainer)
EndEvent

Event OnEquipped(Actor akActor)
	Handle(14, akActor)
EndEvent

Event OnReset()
	Handle(15, None)
EndEvent

Event OnUpdate()
	Handle(16, None)
	Schedule(16)
EndEvent

Event OnUpdateGameTime()
	Handle(17, None)
	Schedule(17)
EndEvent

Event OnDeath(Actor akKiller)
	Handle(20, akKiller)
EndEvent

Event OnDying(Actor akKiller)
	Handle(21, akKiller)
EndEvent

Event OnCombatStateChanged(Actor akTarget, Int aeCombatState)
	If aeCombatState == 1
		Handle(22, akTarget)
	EndIf
	If aeCombatState == 0
		Handle(23, akTarget)
	EndIf
EndEvent

Event OnEnterBleedout()
	Handle(24, None)
EndEvent

Event OnLocationChange(Location akOldLoc, Location akNewLoc)
	Handle(25, None)
EndEvent

Event OnInit()
	Schedule(16)
	Schedule(17)
EndEvent

Function Schedule(Int code)
	Int e = 0
	While EvCode && e < EvCode.Length
		If EvCode[e] == code && EvSecs[e] > 0.0
			If code == 16
				RegisterForSingleUpdate(EvSecs[e])
			Else
				RegisterForSingleUpdateGameTime(EvSecs[e])
			EndIf
			Return
		EndIf
		e += 1
	EndWhile
EndFunction

Function Handle(Int code, ObjectReference akWho)
	Int e = 0
	While EvCode && e < EvCode.Length
		If EvCode[e] == code
			Run(e, akWho, code)
		EndIf
		e += 1
	EndWhile
EndFunction

Bool Function WhoFits(Int e, ObjectReference akWho, Int code)
	Int w = EvWho[e]
	Actor player = Game.GetPlayer()
	Actor who = akWho as Actor
	Bool inside = code == 2 || code == 3
	If code == 4 || code == 5 || code == 6 || code == 15 || code == 16 || code == 17 || code == 24 || code == 25
		Return True
	EndIf
	If w == 1
		Return akWho == player
	ElseIf w == 2
		Return akWho == player || (who && who.IsPlayerTeammate())
	ElseIf w == 3
		Return akWho != player && (!inside || (who && !who.IsDead()))
	ElseIf w == 4
		Return akWho == (EvWhoThing[e] as ObjectReference)
	ElseIf w == 5
		Return who && who.IsInFaction(EvWhoThing[e] as Faction)
	EndIf
	Return !inside || (who && !who.IsDead())
EndFunction

Function Run(Int e, ObjectReference akWho, Int code)
	If !WhoFits(e, akWho, code)
		Return
	EndIf
	If !Fired
		Fired = new Int[16]
		Busy = new Bool[16]
	EndIf
	If (EvOften[e] == 1 && Fired[e] >= 1) || (EvOften[e] == 2 && Fired[e] >= EvTimes[e])
		Return
	EndIf
	If EvSingle[e] && Busy[e]
		Return
	EndIf
	Busy[e] = True
	Fired[e] = Fired[e] + 1
	Int i = EvStart[e]
	Int choice = -1
	While i >= 0 && i < Ops.Length && Ops[i] != 0
		Int o = Ops[i]
		If o == 1
			i = Jumps[i]
		ElseIf o == 2
			If Check(i, akWho, choice) == Nots[i]
				i = Jumps[i]
			Else
				i += 1
			EndIf
		ElseIf o == 4
			If Check(i, akWho, choice) != Nots[i]
				i = Jumps[i]
			Else
				i += 1
			EndIf
		ElseIf o == 3
			choice = (Form3[i] as Message).Show()
			i += 1
		Else
			Act(i, akWho)
			i += 1
		EndIf
	EndWhile
	Busy[e] = False
	ObjectReference m = Me()
	If m && EvAfter[e] >= 1
		m.Disable()
		If EvAfter[e] == 2
			m.Delete()
		EndIf
	EndIf
EndFunction

Bool Function Check(Int i, ObjectReference akWho, Int choice)
	Int c = IntA[i]
	If c == 1
		Return (Form3[i] as Quest).GetStageDone(IntA[i])
	ElseIf c == 2
		Return Compare((Form3[i] as Quest).GetStage(), Cmps[i], Num[i])
	ElseIf c == 3
		Return (Form3[i] as Quest).IsRunning()
	ElseIf c == 4
		Return (Form3[i] as Quest).IsCompleted()
	ElseIf c == 5
		Return (Thing(Kind1[i], Form1[i], akWho) as Actor).IsDead()
	ElseIf c == 6
		Return Compare(Thing(Kind1[i], Form1[i], akWho).GetItemCount((Form3[i] as Form)), Cmps[i], Num[i])
	ElseIf c == 7
		Return Compare((Form3[i] as GlobalVariable).GetValue(), Cmps[i], Num[i])
	ElseIf c == 8
		Return Thing(Kind1[i], Form1[i], akWho).IsEnabled()
	ElseIf c == 9
		Return Thing(Kind1[i], Form1[i], akWho).IsInLocation((Form3[i] as Location))
	ElseIf c == 10
		Return (Form3[i] as Location).IsCleared()
	ElseIf c == 11
		Return Compare(Thing(Kind1[i], Form1[i], akWho).GetDistance(Thing(Kind2[i], Form2[i], akWho)), Cmps[i], Num[i])
	ElseIf c == 12
		Return (Thing(Kind1[i], Form1[i], akWho) as Actor).IsInFaction((Form3[i] as Faction))
	ElseIf c == 13
		Return (Thing(Kind1[i], Form1[i], akWho) as Actor).IsInCombat()
	ElseIf c == 14
		Return Thing(Kind1[i], Form1[i], akWho).HasKeyword((Form3[i] as Keyword))
	ElseIf c == 15
		Return (Form3[i] as Quest).IsObjectiveDisplayed(IntA[i])
	ElseIf c == 16
		Return (Form3[i] as Quest).IsObjectiveCompleted(IntA[i])
	ElseIf c == 17
		Return (Thing(Kind1[i], Form1[i], akWho) as Actor).HasSpell((Form3[i] as Spell))
	ElseIf c == 18
		Return (Thing(Kind1[i], Form1[i], akWho) as Actor).HasMagicEffect((Form3[i] as MagicEffect))
	ElseIf c == 19
		Return Thing(Kind1[i], Form1[i], akWho).IsLocked()
	ElseIf c == 20
		Return Thing(Kind1[i], Form1[i], akWho).GetOpenState() < 3
	ElseIf c == 21
		Return Compare((Thing(Kind1[i], Form1[i], akWho) as Actor).GetLevel(), Cmps[i], Num[i])
	ElseIf c == 22
		Return (Thing(Kind1[i], Form1[i], akWho) as Actor).IsEquipped((Form3[i] as Form))
	ElseIf c == 23
		Return Compare((Form3[i] as GlobalVariable).GetValue(), Cmps[i], Num[i])
	ElseIf c == 24
		Return (Thing(Kind1[i], Form1[i], akWho) as Actor).IsPlayerTeammate()
	ElseIf c == 25
		Return Compare((Thing(Kind1[i], Form1[i], akWho) as Actor).GetRelationshipRank(Game.GetPlayer()), Cmps[i], Num[i])
	ElseIf c == 26
		Return Utility.RandomFloat(0.0, 100.0) < Num[i]
	ElseIf c == 27
		Return (Thing(Kind1[i], Form1[i], akWho) as Actor).IsSneaking()
	ElseIf c == 28
		Return (Thing(Kind1[i], Form1[i], akWho) as Actor).IsWeaponDrawn()
	ElseIf c == 30
		Return Thing(Kind1[i], Form1[i], akWho) == Game.GetPlayer()
	ElseIf c == 29
		Return choice == IntB[i]
	EndIf
	Return False
EndFunction

Function Act(Int i, ObjectReference akWho)
	Int o = Ops[i]
	If o == 10
		(Form3[i] as Quest).SetStage(IntA[i])
	ElseIf o == 11
		(Form3[i] as Quest).SetObjectiveDisplayed(IntA[i])
	ElseIf o == 12
		(Form3[i] as Quest).SetObjectiveCompleted(IntA[i])
	ElseIf o == 13
		(Form3[i] as Quest).SetObjectiveFailed(IntA[i])
	ElseIf o == 14
		Thing(Kind1[i], Form1[i], akWho).Enable((IntB[i] != 0))
	ElseIf o == 15
		Thing(Kind1[i], Form1[i], akWho).Disable((IntB[i] != 0))
	ElseIf o == 16
		If Thing(Kind1[i], Form1[i], akWho).IsEnabled()
			Thing(Kind1[i], Form1[i], akWho).Disable((IntB[i] != 0))
		Else
			Thing(Kind1[i], Form1[i], akWho).Enable((IntB[i] != 0))
		EndIf
	ElseIf o == 17
		Thing(Kind1[i], Form1[i], akWho).Disable()
		Thing(Kind1[i], Form1[i], akWho).Delete()
	ElseIf o == 18
		Thing(Kind1[i], Form1[i], akWho).Activate(Game.GetPlayer())
	ElseIf o == 19
		Thing(Kind1[i], Form1[i], akWho).SetOpen(True)
	ElseIf o == 20
		Thing(Kind1[i], Form1[i], akWho).SetOpen(False)
	ElseIf o == 21
		Thing(Kind1[i], Form1[i], akWho).Lock(True)
	ElseIf o == 22
		Thing(Kind1[i], Form1[i], akWho).Lock(False)
	ElseIf o == 23
		Thing(Kind1[i], Form1[i], akWho).AddItem((Form3[i] as Form), IntA[i])
	ElseIf o == 24
		Thing(Kind1[i], Form1[i], akWho).RemoveItem((Form3[i] as Form), IntA[i])
	ElseIf o == 25
		Thing(Kind1[i], Form1[i], akWho).MoveTo(Thing(Kind2[i], Form2[i], akWho))
	ElseIf o == 26
		(Form3[i] as Sound).Play(Thing(Kind1[i], Form1[i], akWho))
	ElseIf o == 27
		Debug.Notification(Text[i])
	ElseIf o == 28
		(Form3[i] as Message).Show()
	ElseIf o == 29
		Utility.Wait(Num[i])
	ElseIf o == 30
		(Form3[i] as Quest).Start()
	ElseIf o == 31
		(Form3[i] as Quest).Stop()
	ElseIf o == 32
		(Form3[i] as Scene).Start()
	ElseIf o == 33
		(Thing(Kind1[i], Form1[i], akWho) as Actor).SetFactionRank((Form3[i] as Faction), IntA[i])
	ElseIf o == 34
		(Thing(Kind1[i], Form1[i], akWho) as Actor).RemoveFromFaction((Form3[i] as Faction))
	ElseIf o == 35
		(Thing(Kind1[i], Form1[i], akWho) as Actor).SetRelationshipRank(Game.GetPlayer(), IntA[i])
	ElseIf o == 36
		(Thing(Kind1[i], Form1[i], akWho) as Actor).EvaluatePackage()
	ElseIf o == 37
		(Form3[i] as Spell).Cast(Thing(Kind1[i], Form1[i], akWho), Thing(Kind2[i], Form2[i], akWho))
	ElseIf o == 38
		(Thing(Kind1[i], Form1[i], akWho) as Actor).AddSpell((Form3[i] as Spell))
	ElseIf o == 39
		(Thing(Kind1[i], Form1[i], akWho) as Actor).RemoveSpell((Form3[i] as Spell))
	ElseIf o == 40
		Thing(Kind1[i], Form1[i], akWho).PlaceAtMe((Form3[i] as Form))
	ElseIf o == 41
		(Thing(Kind1[i], Form1[i], akWho) as Actor).Kill()
	ElseIf o == 42
		(Thing(Kind1[i], Form1[i], akWho) as Actor).StartCombat((Thing(Kind2[i], Form2[i], akWho) as Actor))
	ElseIf o == 43
		Thing(Kind1[i], Form1[i], akWho).AddToMap((IntB[i] != 0))
	ElseIf o == 44
		Thing(Kind1[i], Form1[i], akWho).BlockActivation((IntB[i] != 0))
	ElseIf o == 45
		(Form3[i] as GlobalVariable).SetValue(Num[i])
	ElseIf o == 46
		(Form3[i] as GlobalVariable).Mod(Num[i])
	EndIf
EndFunction

ObjectReference Function Thing(Int k, Form t, ObjectReference akWho)
	If k == 1
		Return t as ObjectReference
	ElseIf k == 2
		Return Me()
	ElseIf k == 3
		Return Game.GetPlayer()
	ElseIf k == 4
		Return akWho
	ElseIf k == 5
		ObjectReference m = Me()
		If m
			Return m.GetLinkedRef(t as Keyword)
		EndIf
	EndIf
	Return None
EndFunction

Bool Function Compare(Float afX, Int aiCmp, Float afY)
	If aiCmp == 0
		Return afX == afY
	ElseIf aiCmp == 1
		Return afX != afY
	ElseIf aiCmp == 2
		Return afX > afY
	ElseIf aiCmp == 3
		Return afX >= afY
	ElseIf aiCmp == 4
		Return afX < afY
	EndIf
	Return afX <= afY
EndFunction

