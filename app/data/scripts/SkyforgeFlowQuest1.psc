Scriptname SkyforgeFlowQuest1 extends Quest Hidden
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

Function Fragment_0()
	RunStep(0)
EndFunction

Function Fragment_1()
	RunStep(1)
EndFunction

Function Fragment_2()
	RunStep(2)
EndFunction

Function Fragment_3()
	RunStep(3)
EndFunction

Function Fragment_4()
	RunStep(4)
EndFunction

Function Fragment_5()
	RunStep(5)
EndFunction

Function Fragment_6()
	RunStep(6)
EndFunction

Function Fragment_7()
	RunStep(7)
EndFunction

Function Fragment_8()
	RunStep(8)
EndFunction

Function Fragment_9()
	RunStep(9)
EndFunction

Function Fragment_10()
	RunStep(10)
EndFunction

Function Fragment_11()
	RunStep(11)
EndFunction

Function Fragment_12()
	RunStep(12)
EndFunction

Function Fragment_13()
	RunStep(13)
EndFunction

Function Fragment_14()
	RunStep(14)
EndFunction

Function Fragment_15()
	RunStep(15)
EndFunction

Function Fragment_16()
	RunStep(16)
EndFunction

Function Fragment_17()
	RunStep(17)
EndFunction

Function Fragment_18()
	RunStep(18)
EndFunction

Function Fragment_19()
	RunStep(19)
EndFunction

Function Fragment_20()
	RunStep(20)
EndFunction

Function Fragment_21()
	RunStep(21)
EndFunction

Function Fragment_22()
	RunStep(22)
EndFunction

Function Fragment_23()
	RunStep(23)
EndFunction

Function Fragment_24()
	RunStep(24)
EndFunction

Function Fragment_25()
	RunStep(25)
EndFunction

Function Fragment_26()
	RunStep(26)
EndFunction

Function Fragment_27()
	RunStep(27)
EndFunction

Function Fragment_28()
	RunStep(28)
EndFunction

Function Fragment_29()
	RunStep(29)
EndFunction

Function Fragment_30()
	RunStep(30)
EndFunction

Function Fragment_31()
	RunStep(31)
EndFunction

Function Fragment_32()
	RunStep(32)
EndFunction

Function Fragment_33()
	RunStep(33)
EndFunction

Function Fragment_34()
	RunStep(34)
EndFunction

Function Fragment_35()
	RunStep(35)
EndFunction

Function Fragment_36()
	RunStep(36)
EndFunction

Function Fragment_37()
	RunStep(37)
EndFunction

Function Fragment_38()
	RunStep(38)
EndFunction

Function Fragment_39()
	RunStep(39)
EndFunction

Function Fragment_40()
	RunStep(40)
EndFunction

Function Fragment_41()
	RunStep(41)
EndFunction

Function Fragment_42()
	RunStep(42)
EndFunction

Function Fragment_43()
	RunStep(43)
EndFunction

Function Fragment_44()
	RunStep(44)
EndFunction

Function Fragment_45()
	RunStep(45)
EndFunction

Function Fragment_46()
	RunStep(46)
EndFunction

Function Fragment_47()
	RunStep(47)
EndFunction

Function Fragment_48()
	RunStep(48)
EndFunction

Function Fragment_49()
	RunStep(49)
EndFunction

Function Fragment_50()
	RunStep(50)
EndFunction

Function Fragment_51()
	RunStep(51)
EndFunction

Function Fragment_52()
	RunStep(52)
EndFunction

Function Fragment_53()
	RunStep(53)
EndFunction

Function Fragment_54()
	RunStep(54)
EndFunction

Function Fragment_55()
	RunStep(55)
EndFunction

Function Fragment_56()
	RunStep(56)
EndFunction

Function Fragment_57()
	RunStep(57)
EndFunction

Function Fragment_58()
	RunStep(58)
EndFunction

Function Fragment_59()
	RunStep(59)
EndFunction

Function Fragment_60()
	RunStep(60)
EndFunction

Function Fragment_61()
	RunStep(61)
EndFunction

Function Fragment_62()
	RunStep(62)
EndFunction

Function Fragment_63()
	RunStep(63)
EndFunction

Function Fragment_64()
	RunStep(64)
EndFunction

Function Fragment_65()
	RunStep(65)
EndFunction

Function Fragment_66()
	RunStep(66)
EndFunction

Function Fragment_67()
	RunStep(67)
EndFunction

Function Fragment_68()
	RunStep(68)
EndFunction

Function Fragment_69()
	RunStep(69)
EndFunction

Function Fragment_70()
	RunStep(70)
EndFunction

Function Fragment_71()
	RunStep(71)
EndFunction

Function Fragment_72()
	RunStep(72)
EndFunction

Function Fragment_73()
	RunStep(73)
EndFunction

Function Fragment_74()
	RunStep(74)
EndFunction

Function Fragment_75()
	RunStep(75)
EndFunction

Function Fragment_76()
	RunStep(76)
EndFunction

Function Fragment_77()
	RunStep(77)
EndFunction

Function Fragment_78()
	RunStep(78)
EndFunction

Function Fragment_79()
	RunStep(79)
EndFunction

Function Fragment_80()
	RunStep(80)
EndFunction

Function Fragment_81()
	RunStep(81)
EndFunction

Function Fragment_82()
	RunStep(82)
EndFunction

Function Fragment_83()
	RunStep(83)
EndFunction

Function Fragment_84()
	RunStep(84)
EndFunction

Function Fragment_85()
	RunStep(85)
EndFunction

Function Fragment_86()
	RunStep(86)
EndFunction

Function Fragment_87()
	RunStep(87)
EndFunction

Function Fragment_88()
	RunStep(88)
EndFunction

Function Fragment_89()
	RunStep(89)
EndFunction

Function Fragment_90()
	RunStep(90)
EndFunction

Function Fragment_91()
	RunStep(91)
EndFunction

Function Fragment_92()
	RunStep(92)
EndFunction

Function Fragment_93()
	RunStep(93)
EndFunction

Function Fragment_94()
	RunStep(94)
EndFunction

Function Fragment_95()
	RunStep(95)
EndFunction

Function Fragment_96()
	RunStep(96)
EndFunction

Function Fragment_97()
	RunStep(97)
EndFunction

Function Fragment_98()
	RunStep(98)
EndFunction

Function Fragment_99()
	RunStep(99)
EndFunction
