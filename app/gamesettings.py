"""Skyrim's own settings: Skyrim.ini, SkyrimPrefs.ini and SkyrimCustom.ini (Documents/My Games/Skyrim Special
Edition), and the settings files of SKSE plugins that change how the game's program works (SSE Engine Fixes'
EngineFixes.toml, SSE Display Tweaks' SSEDisplayTweaks.ini) when they're installed; read and changed in place.

The page (web/gamesettings.js, Edit › Skyrim settings) works like Morrowind Workshop's OpenMW settings: Popular, All
settings and Changed, a search over names and what they do, one row a setting with the file it's in, what it does
written out, the right control, "changed" and a way back to the default.

What it does and its default: the catalogue below for the settings whose effect is documented; defaults are read from
the game's own default files (Skyrim_Default.ini for Skyrim.ini, the game folder's Skyrim\\SkyrimPrefs.ini for
SkyrimPrefs.ini, Low/Medium/High/Ultra.ini for the presets) and only otherwise from the catalogue ('built in'). A
setting nobody documented says so. SKSE plugins' rows take what they do from the comments above them in their own file.

Which value counts: SkyrimCustom.ini is read after Skyrim.ini, so a line there wins over the same line in Skyrim.ini; a
setting that's in SkyrimCustom.ini is changed there. (Whether it also wins over SkyrimPrefs.ini isn't documented for
Skyrim Special Edition: both are shown.)

Safety: a change rewrites only the lines it changes (comments, order, spacing, the file's encoding and line ends kept;
floats keep the decimals the line had), adds a key that isn't there to its section, removes a line only when a row is
put back to the game's own value, and keeps the file as it was in backups/ini first. Nothing is written while Skyrim
runs or while Play here has the files changed (they'd be put back over it when the game closes). [Bethesda.net] (the
account's IDs) isn't shown or changed.

For a test copy: SKYFORGE_INI_FOLDER points it at another folder than My Games, SKYFORGE_SKSE_FOLDER at another
SKSE\\Plugins folder."""
import os
import re
import shutil
import subprocess
import sys
import time

import home
import playtest

PREFS, MAIN, CUSTOM = 'SkyrimPrefs.ini', 'Skyrim.ini', 'SkyrimCustom.ini'
FILES = (PREFS, MAIN, CUSTOM)
HIDDEN_SECTIONS = {'bethesda.net'}          # (account IDs: nothing to set by hand)
PRESETS = ('Low', 'Medium', 'High', 'Ultra')
# SKSE plugins whose settings change the game's program: (file, where under Data, the plugin's name, format)
PLUGIN_CONFIGS = [
    ('EngineFixes.toml', 'SKSE\\Plugins\\EngineFixes.toml', 'SSE Engine Fixes', 'toml'),
    ('SSEDisplayTweaks.ini', 'SKSE\\Plugins\\SSEDisplayTweaks.ini', 'SSE Display Tweaks', 'ini'),
]
CONFIG_NAMES = tuple(c[0] for c in PLUGIN_CONFIGS)

# ---------- the catalogue: (file, section, key, label, kind, extra, what it does) ----------
# kind: bool | int | float | choice | text. extra: choices [[value, label]], min/max/step, default (only for one the
# game's default files don't hold and whose built-in value is documented), pop (in Popular). An empty 'what it does'
# shows as not documented.
P, M = PREFS, MAIN
_ONOFF = [[0, 'Off'], [1, 'On']]
GROUPS = [
    ('Display', [
        (P, 'Display', 'iSize W', 'Width', 'int', {'min': 640, 'max': 7680, 'pop': 1}, 'The game\'s width in pixels.'),
        (P, 'Display', 'iSize H', 'Height', 'int', {'min': 480, 'max': 4320, 'pop': 1}, 'The game\'s height in pixels.'),
        (P, 'Display', 'bFull Screen', 'Full screen', 'bool', {'pop': 1}, 'Exclusive full screen. Off: the game runs in a window.'),
        (P, 'Display', 'bBorderless', 'Borderless window', 'bool', {'pop': 1}, 'A window without a frame. With full screen off and the size of your screen it fills the screen and switches to other programs quickly.'),
        (P, 'Display', 'iVSyncPresentInterval', 'Vertical sync', 'choice', {'choices': _ONOFF, 'default': '1', 'pop': 1}, 'Holds the frame rate to the screen\'s. The game\'s physics are made for 60 frames a second: with it off and a faster frame rate, things can shake, fly off or run too fast.'),
        (P, 'Display', 'fGamma', 'Brightness (gamma)', 'float', {'min': 0.5, 'max': 1.5, 'step': 0.05, 'pop': 1}, 'The brightness slider in the game\'s Display menu.'),
        (M, 'Display', 'bAllowScreenshot', 'Screenshots', 'bool', {}, 'Print Screen saves a screenshot as ScreenShot<n>.png in the game\'s folder.'),
        (P, 'Display', 'iScreenShotIndex', 'Next screenshot number', 'int', {'min': 0}, 'The number the next screenshot\'s file gets; the game counts it up itself.'),
        (P, 'Display', 'bUse64bitsHDRRenderTarget', '64-bit colour buffer', 'bool', {}, 'Draws the picture with more colour precision before it reaches the screen (less banding in skies and fog), at some cost in speed.'),
        (P, 'Display', 'iSaveGameScreenShotWidth', 'Save picture width', 'int', {}, 'Size of the picture stored in each save.'),
        (P, 'Display', 'iSaveGameScreenShotHeight', 'Save picture height', 'int', {}, 'Size of the picture stored in each save.'),
        (M, 'Launcher', 'bEnableFileSelection', 'Data Files in the launcher', 'bool', {}, 'Lets the old Skyrim launcher choose plugins (Data Files). Nothing else reads it.'),
    ]),
    ('Graphics', [
        (P, 'Display', 'iShadowMapResolution', 'Shadow detail', 'choice', {'choices': [[512, 'Lowest (512)'], [1024, 'Low (1024)'], [2048, 'Medium (2048)'], [4096, 'High (4096)'], [8192, 'Ultra (8192)']], 'pop': 1}, 'The size of the shadow maps: sharper shadows cost video memory and speed. The game\'s menu sets it.'),
        (P, 'Display', 'fShadowDistance', 'Shadow distance (outside)', 'float', {'min': 1000, 'max': 20000, 'step': 500, 'pop': 1}, 'How far away things still cast shadows outdoors. Further spreads the same shadow map over more ground, so near shadows get blockier.'),
        (P, 'Display', 'fInteriorShadowDistance', 'Shadow distance (inside)', 'float', {'min': 500, 'max': 10000, 'step': 250}, 'How far away things still cast shadows in interiors.'),
        (P, 'Display', 'iNumFocusShadow', 'Close-up shadows', 'int', {'min': 0, 'max': 4}, 'How many characters near the camera get a shadow map of their own ("focus shadows").'),
        (P, 'Display', 'bTreesReceiveShadows', 'Shadows on trees', 'bool', {}, 'Trees are darkened by the shadows falling on them.'),
        (P, 'Display', 'bDrawLandShadows', 'Shadows on land from land', 'bool', {}, 'Hills and mountains cast shadows on the ground.'),
        (P, 'Display', 'bSAOEnable', 'Ambient occlusion', 'bool', {'pop': 1}, 'Soft shadows in corners, creases and where things meet the ground (SSAO).'),
        (P, 'Display', 'bUseTAA', 'Anti-aliasing (TAA)', 'bool', {'pop': 1}, 'Temporal anti-aliasing: smooths jagged edges using earlier frames; the picture gets a little softer. The game\'s menu sets TAA, FXAA or neither.'),
        (P, 'Display', 'bFXAAEnabled', 'Anti-aliasing (FXAA)', 'bool', {}, 'The cheaper, blurrier kind of anti-aliasing. Use it or TAA, not both.'),
        (P, 'Display', 'bVolumetricLightingEnable', 'God rays', 'bool', {'pop': 1}, 'Volumetric lighting: shafts of sunlight through the air.'),
        (P, 'Display', 'iVolumetricLightingQuality', 'God ray quality', 'choice', {'choices': [[0, 'Low'], [1, 'Medium'], [2, 'High']]}, 'How finely the light shafts are worked out.'),
        (P, 'Display', 'bScreenSpaceReflectionEnabled', 'Reflections', 'bool', {}, 'Screen-space reflections on wet and shiny surfaces (only of what\'s on screen).'),
        (P, 'Display', 'bEnableImprovedSnow', 'Improved snow', 'bool', {}, 'The Special Edition\'s snow shader on snowy surfaces.'),
        (P, 'Display', 'bToggleSparkles', 'Snow sparkles', 'bool', {}, 'Glints on snow.'),
        (P, 'Display', 'bUsePrecipitationOcclusion', 'Rain and snow stay out from under roofs', 'bool', {}, 'Rain and snow don\'t fall through roofs, overhangs and trees.'),
        (P, 'Display', 'bEnableProjecteUVDiffuseNormals', 'Projected textures', 'bool', {}, ''),
        (P, 'Display', 'bIBLFEnable', 'IBLF', 'bool', {}, ''),
        (P, 'Imagespace', 'bDoDepthOfField', 'Depth of field', 'bool', {'pop': 1}, 'Blurs what\'s far away (and what\'s near in some menus and scenes).'),
        (P, 'Imagespace', 'bLensFlare', 'Lens flare', 'bool', {}, 'Rings and streaks round the sun and bright lights.'),
        (M, 'Imagespace', 'iRadialBlurLevel', 'Radial blur', 'int', {}, ''),
        (P, 'Decals', 'bDecals', 'Decals', 'bool', {}, 'Blood splatter, scorch marks and the like on walls and the ground.'),
        (P, 'Decals', 'bSkinnedDecals', 'Blood on people', 'bool', {}, 'Decals on characters and creatures.'),
        (P, 'Decals', 'uMaxDecals', 'Most decals', 'int', {'min': 0}, 'How many decals on walls and the ground at once.'),
        (P, 'Decals', 'uMaxSkinDecals', 'Most decals on people', 'int', {'min': 0}, 'How many decals on characters at once.'),
        (M, 'Decals', 'uMaxSkinDecalPerActor', 'Most decals on one person', 'int', {'min': 0}, 'How many decals one character can carry.'),
        (P, 'Display', 'iMaxDecalsPerFrame', 'New decals a frame', 'int', {'min': 0}, 'How many decals can be made in one frame.'),
        (P, 'Display', 'iMaxSkinDecalsPerFrame', 'New decals on people a frame', 'int', {'min': 0}, 'How many decals on characters can be made in one frame.'),
        (P, 'Particles', 'iMaxDesired', 'Particles', 'int', {'min': 250, 'max': 10000}, 'How many particles (smoke, sparks, snowflakes, magic) at once.'),
    ]),
    ('Water', [
        (P, 'Water', 'bUseWaterReflections', 'Water reflections', 'bool', {}, 'Water reflects what\'s round it.'),
        (P, 'Water', 'bUseWaterRefractions', 'Water refraction', 'bool', {}, 'What\'s under water is bent by its surface.'),
        (P, 'Water', 'bUseWaterDisplacements', 'Ripples', 'bool', {}, 'Ripples where things move through water.'),
        (P, 'Water', 'bUseWaterDepth', 'Water depth', 'bool', {}, 'Deeper water looks darker and murkier.'),
        (P, 'Water', 'bReflectLODObjects', 'Reflect distant objects', 'bool', {}, 'Distant (LOD) buildings and rocks show in water reflections.'),
        (P, 'Water', 'bReflectLODLand', 'Reflect distant land', 'bool', {}, 'Distant land shows in water reflections.'),
        (P, 'Water', 'bReflectLODTrees', 'Reflect distant trees', 'bool', {}, 'Distant trees show in water reflections.'),
        (P, 'Water', 'bReflectSky', 'Reflect the sky', 'bool', {}, 'The sky shows in water reflections.'),
        (P, 'Water', 'bUseWaterReflectionBlur', 'Blurred reflections', 'bool', {}, 'Water reflections are softened.'),
        (P, 'Water', 'iWaterReflectWidth', 'Reflection width', 'int', {}, 'Size of the picture water reflects, in pixels.'),
        (P, 'Water', 'iWaterReflectHeight', 'Reflection height', 'int', {}, 'Size of the picture water reflects, in pixels.'),
    ]),
    ('Grass and trees', [
        (P, 'Grass', 'fGrassStartFadeDistance', 'Grass distance', 'float', {'min': 0, 'max': 18000, 'step': 500, 'pop': 1}, 'Where grass starts to fade out. The game\'s Grass Fade slider; held between the two limits below.'),
        (M, 'Grass', 'fGrassMaxStartFadeDistance', 'Grass distance, most', 'float', {'min': 0, 'max': 18000, 'step': 500}, 'The furthest grass distance the slider can set.'),
        (M, 'Grass', 'fGrassMinStartFadeDistance', 'Grass distance, least', 'float', {'min': 0, 'max': 18000, 'step': 500}, 'The nearest grass distance the slider can set.'),
        (M, 'Grass', 'fGrassFadeRange', 'Grass fade length', 'float', {}, 'Over how much distance grass fades out once it starts.'),
        (M, 'Grass', 'iMinGrassSize', 'Grass spacing', 'int', {'min': 20, 'max': 120}, 'Space between grass: lower is denser grass and slower.'),
        (M, 'Grass', 'bAllowCreateGrass', 'Grass', 'bool', {}, 'Grass is grown on the ground.'),
        (M, 'Grass', 'bAllowLoadGrass', 'Grass from a cache', 'bool', {}, 'Grass is loaded from pre-made .gid files (a grass cache) instead of being worked out while you play.'),
        (P, 'Trees', 'bRenderSkinnedTrees', 'Swaying trees', 'bool', {}, 'Trees whose branches move in the wind.'),
        (P, 'Trees', 'uiMaxSkinnedTreesToRender', 'Most swaying trees', 'int', {'min': 0}, 'How many moving trees are drawn at once.'),
        (P, 'Display', 'fLeafAnimDampenDistStart', 'Leaves calm down from', 'float', {}, ''),
        (P, 'Display', 'fLeafAnimDampenDistEnd', 'Leaves still at', 'float', {}, ''),
    ]),
    ('Distance and LOD', [
        (P, 'LOD', 'fLODFadeOutMultObjects', 'Objects', 'float', {'min': 1, 'max': 30, 'step': 0.5, 'pop': 1}, 'How far away objects are drawn in full (the Object Fade slider). Beyond it they fade out or swap for their distant (LOD) version.'),
        (P, 'LOD', 'fLODFadeOutMultActors', 'People and creatures', 'float', {'min': 1, 'max': 30, 'step': 0.5, 'pop': 1}, 'How far away characters and creatures are drawn (the Actor Fade slider).'),
        (P, 'LOD', 'fLODFadeOutMultItems', 'Items', 'float', {'min': 1, 'max': 30, 'step': 0.5}, 'How far away small items are drawn (the Item Fade slider).'),
        (P, 'LOD', 'fLODFadeOutMultSkyCell', 'Sky cell things', 'float', {}, ''),
        (P, 'TerrainManager', 'fTreeLoadDistance', 'Trees', 'float', {'min': 10000, 'max': 150000, 'step': 5000}, 'How far away trees are drawn in full before their distant (LOD) version takes over.'),
        (P, 'TerrainManager', 'fBlockLevel0Distance', 'Near land detail', 'float', {'min': 10000, 'max': 120000, 'step': 5000}, 'Where the most detailed distant land (LOD level 4) ends.'),
        (P, 'TerrainManager', 'fBlockLevel1Distance', 'Middle land detail', 'float', {'min': 20000, 'max': 180000, 'step': 5000}, 'Where the middle distant land (LOD level 8) ends.'),
        (P, 'TerrainManager', 'fBlockMaximumDistance', 'Far land', 'float', {'min': 50000, 'max': 500000, 'step': 10000}, 'How far distant land is drawn at all.'),
        (P, 'TerrainManager', 'fSplitDistanceMult', 'Land detail swap', 'float', {'min': 0.25, 'max': 4, 'step': 0.25}, 'How far out land keeps its detail before swapping to the next distant level: higher is further.'),
        (P, 'General', 'uLargeRefLODGridSize', 'Large things drawn in full', 'int', {'min': 5, 'max': 15, 'step': 2}, 'How many cells across big things (marked "large references": rocks, buildings) are drawn in full instead of as distant LOD. Odd numbers.'),
        (M, 'General', 'uGridsToLoad', 'Cells loaded round you', 'choice', {'choices': [[5, '5 (the game\'s)'], [7, '7'], [9, '9'], [11, '11']], 'default': '5'}, 'How many cells across the game keeps fully loaded round you (scripts, people, physics). More is known to break scripted events, slow saves and make saves that crash when loaded with less: change it only with uExterior Cell Buffer as (cells + 1) squared.'),
        (P, 'Display', 'fMeshLODLevel1FadeDist', 'Object detail level 1', 'float', {}, 'Distance where objects swap to their first lower-detail mesh.'),
        (P, 'Display', 'fMeshLODLevel2FadeDist', 'Object detail level 2', 'float', {}, 'Distance where objects swap to their second lower-detail mesh.'),
        (P, 'Display', 'fMeshLODLevel1FadeTreeDistance', 'Tree detail level 1', 'float', {}, ''),
        (P, 'Display', 'fMeshLODLevel2FadeTreeDistance', 'Tree detail level 2', 'float', {}, ''),
        (P, 'Display', 'fTreesMidLODSwitchDist', 'Trees middle LOD', 'float', {}, ''),
        (P, 'Display', 'fLightLODStartFade', 'Lights fade from', 'float', {}, 'Distance where lights start to fade out.'),
        (M, 'Display', 'fLightLODMaxStartFade', 'Lights fade from, most', 'float', {}, ''),
        (M, 'Display', 'fShadowLODMaxStartFade', 'Shadows fade from, most', 'float', {}, ''),
        (M, 'Display', 'fSpecularLODMaxStartFade', 'Shine fades from, most', 'float', {}, ''),
        (P, 'MAIN', 'fSkyCellRefFadeDistance', 'Sky cell things fade', 'float', {}, ''),
        (P, 'Clouds', 'fCloudLevel0Distance', 'Clouds, near', 'float', {}, ''),
        (P, 'Clouds', 'fCloudLevel1Distance', 'Clouds, middle', 'float', {}, ''),
        (P, 'Clouds', 'fCloudLevel2Distance', 'Clouds, far', 'float', {}, ''),
        (P, 'Clouds', 'fCloudNearFadeDistance', 'Clouds fade, near', 'float', {}, ''),
    ]),
    ('Camera and field of view', [
        (M, 'Display', 'fDefaultWorldFOV', 'Field of view', 'float', {'min': 60, 'max': 120, 'step': 1, 'pop': 1}, 'Horizontal field of view in degrees. Not in the game\'s default files: added to Skyrim.ini on Save. The console\'s fov command changes it while playing.'),
        (M, 'Display', 'fDefault1stPersonFOV', 'Field of view, own hands', 'float', {'min': 60, 'max': 120, 'step': 1}, 'Field of view for your arms and weapon in first person. Not in the game\'s default files: added to Skyrim.ini on Save.'),
        (M, 'Camera', 'fOverShoulderPosX', 'Third person camera, sideways', 'float', {'min': -100, 'max': 100, 'step': 5}, 'Moves the third-person camera to the side (over the shoulder).'),
        (M, 'Camera', 'fOverShoulderPosZ', 'Third person camera, up', 'float', {'min': -100, 'max': 100, 'step': 5}, 'Moves the third-person camera up or down.'),
        (M, 'Camera', 'fOverShoulderCombatPosX', 'Combat camera, sideways', 'float', {'min': -100, 'max': 100, 'step': 5}, 'The same with a weapon drawn.'),
        (M, 'Camera', 'fOverShoulderCombatPosZ', 'Combat camera, up', 'float', {'min': -100, 'max': 100, 'step': 5}, 'The same with a weapon drawn.'),
        (M, 'Camera', 'fOverShoulderCombatAddY', 'Combat camera, closer', 'float', {'min': -200, 'max': 200, 'step': 5}, 'With a weapon drawn, how much nearer (or further, negative) the camera comes.'),
        (M, 'Camera', 'fVanityModeMinDist', 'Camera distance, least', 'float', {}, 'How close the third-person camera can be scrolled in.'),
        (M, 'Camera', 'fVanityModeMaxDist', 'Camera distance, most', 'float', {}, 'How far the third-person camera can be scrolled out.'),
        (M, 'Camera', 'fMouseWheelZoomSpeed', 'Zoom speed', 'float', {}, 'How fast the mouse wheel moves the camera in and out.'),
        (M, 'Camera', 'fMouseWheelZoomIncrement', 'Zoom step', 'float', {}, 'How far one notch of the mouse wheel moves the camera.'),
        (M, 'Camera', 'fAutoVanityModeDelay', 'Idle camera after (s)', 'float', {'min': 0}, 'Seconds standing still before the camera starts circling round you. Very high: never.'),
    ]),
    ('Controls and mouse', [
        (P, 'Controls', 'fMouseHeadingSensitivity', 'Mouse sensitivity', 'float', {'min': 0.001, 'max': 0.05, 'step': 0.0005, 'pop': 1}, 'The Look Sensitivity slider.'),
        (M, 'Controls', 'bMouseAcceleration', 'Mouse acceleration', 'bool', {'default': '1', 'pop': 1}, 'Faster mouse moves turn further. Off: the same move always turns the same amount.'),
        (M, 'Controls', 'fMouseHeadingXScale', 'Mouse, left and right', 'float', {'default': '0.02'}, 'Horizontal mouse speed. The game moves the view more slowly up and down than sideways; set up and down to 1.5 times this to even them out on a 16:9 screen.'),
        (M, 'Controls', 'fMouseHeadingYScale', 'Mouse, up and down', 'float', {'default': '0.02'}, 'Vertical mouse speed (see left and right).'),
        (P, 'Controls', 'bInvertYValues', 'Invert looking up and down', 'bool', {}, 'Mouse or stick forward looks down.'),
        (P, 'Controls', 'bAlwaysRunByDefault', 'Always run', 'bool', {}, 'Run unless the run key is held.'),
        (P, 'MAIN', 'bGamepadEnable', 'Gamepad', 'bool', {'pop': 1}, 'Use a gamepad. On, the game shows a gamepad\'s buttons in menus when one is connected.'),
        (P, 'Controls', 'fGamepadHeadingSensitivity', 'Gamepad look sensitivity', 'float', {'min': 0.1, 'max': 2, 'step': 0.05}, 'How fast the right stick turns you.'),
        (P, 'Controls', 'bGamePadRumble', 'Gamepad rumble', 'bool', {}, 'The gamepad vibrates.'),
        (P, 'Interface', 'fMouseCursorSpeed', 'Menu cursor speed', 'float', {'min': 0.2, 'max': 3, 'step': 0.1}, 'How fast the mouse pointer moves in menus.'),
        (M, 'Combat', 'fMagnetismStrafeHeadingMult', 'Aim pull while strafing', 'float', {'min': 0, 'max': 1, 'step': 0.1}, 'How much the view is pulled towards an enemy as you move sideways ("magnetism"). 0: not at all.'),
        (M, 'Combat', 'fMagnetismLookingMult', 'Aim pull while looking', 'float', {'min': 0, 'max': 1, 'step': 0.1}, 'How much the view is pulled towards an enemy as you look round. 0: not at all.'),
    ]),
    ('Interface', [
        (P, 'MAIN', 'bCrosshairEnabled', 'Crosshair', 'bool', {'pop': 1}, 'The aiming dot in the middle of the screen.'),
        (P, 'Interface', 'bShowCompass', 'Compass', 'bool', {'pop': 1}, 'The compass at the top of the screen.'),
        (P, 'MAIN', 'fHUDOpacity', 'HUD opacity', 'float', {'min': 0, 'max': 1, 'step': 0.05}, 'How solid the compass, bars and crosshair are. 0: invisible.'),
        (P, 'GamePlay', 'bShowQuestMarkers', 'Quest markers', 'bool', {'pop': 1}, 'Quest targets on the compass and map.'),
        (P, 'GamePlay', 'bShowFloatingQuestMarkers', 'Floating quest markers', 'bool', {}, 'Quest markers floating over the target in the world.'),
        (P, 'Interface', 'bDialogueSubtitles', 'Dialogue subtitles', 'bool', {'pop': 1}, 'Subtitles for conversations you\'re in.'),
        (P, 'Interface', 'bGeneralSubtitles', 'General subtitles', 'bool', {}, 'Subtitles for what people round you say.'),
        (M, 'Interface', 'bShowTutorials', 'Tutorial hints', 'bool', {}, 'The help messages that pop up the first time you do something.'),
        (M, 'Interface', 'fSafeZoneX', 'HUD margin, sides', 'float', {}, 'How far in from the left and right edges the HUD sits.'),
        (M, 'Interface', 'fSafeZoneY', 'HUD margin, top and bottom', 'float', {}, 'How far in from the top and bottom edges the HUD sits.'),
        (M, 'General', 'sIntroSequence', 'Intro movie', 'text', {}, 'The movie played before the main menu (BGS_Logo.bik). Empty: none.'),
        (M, 'General', 'sLanguage', 'Language', 'choice', {'choices': [[v, v.title()] for v in ('ENGLISH', 'FRENCH', 'GERMAN', 'ITALIAN', 'SPANISH', 'POLISH', 'RUSSIAN', 'JAPANESE', 'CHINESE')]}, 'Which Strings files (and voices) the game reads.'),
    ]),
    ('Gameplay', [
        (P, 'GamePlay', 'iDifficulty', 'Difficulty', 'choice', {'choices': [[0, 'Novice'], [1, 'Apprentice'], [2, 'Adept'], [3, 'Expert'], [4, 'Master'], [5, 'Legendary']], 'pop': 1}, 'The difficulty in the game\'s Gameplay menu: how much damage you deal and take.'),
        (P, 'SaveGame', 'fAutosaveEveryXMins', 'Autosave every (minutes)', 'float', {'min': 0, 'max': 120, 'step': 5}, 'How often the game saves by itself, in minutes (the game\'s menu offers 5 to 60).'),
        (P, 'MAIN', 'bSaveOnRest', 'Save on rest', 'bool', {}, 'Save when you sleep.'),
        (P, 'MAIN', 'bSaveOnWait', 'Save on wait', 'bool', {}, 'Save when you wait.'),
        (P, 'MAIN', 'bSaveOnTravel', 'Save on fast travel', 'bool', {}, 'Save when you fast travel.'),
        (P, 'MAIN', 'bSaveOnPause', 'Save on pause', 'bool', {}, 'Save when you open the pause menu.'),
        (M, 'General', 'SLocalSavePath', 'Saves folder', 'text', {}, 'The folder under My Games\\Skyrim Special Edition the game keeps saves in.'),
        (M, 'General', 'bAlwaysActive', 'Keep running in the background', 'bool', {}, 'The game keeps running when you switch to another program.'),
        (M, 'General', 'sStartingConsoleCommand', 'Console command at start', 'text', {}, 'A console command run as the game starts; "bat <file>" runs the commands in a text file. Skyforge\'s Play here sets this while you play and puts it back after.'),
        (M, 'Actor', 'bUseNavMeshForMovement', 'Use the navmesh to move', 'bool', {}, ''),
    ]),
    ('Sound', [
        (P, 'AudioMenu', 'fAudioMasterVolume', 'Master volume', 'float', {'min': 0, 'max': 1, 'step': 0.05, 'pop': 1}, 'The Master slider in the game\'s Audio menu.'),
        (M, 'Audio', 'fMusicDuckingSeconds', 'Music fades down over (s)', 'float', {'min': 0, 'max': 20, 'step': 0.5}, 'Music is turned down ("ducked") under some sounds, such as a conversation; this is how long that takes.'),
        (M, 'Audio', 'fMusicUnDuckingSeconds', 'Music comes back over (s)', 'float', {'min': 0, 'max': 20, 'step': 0.5}, 'How long music takes to come back up afterwards.'),
        (M, 'Audio', 'fMenuModeFadeOutTime', 'Menu fade out (s)', 'float', {}, ''),
        (M, 'Audio', 'fMenuModeFadeInTime', 'Menu fade in (s)', 'float', {}, ''),
    ]),
    ('Papyrus', [
        (M, 'Papyrus', 'bEnableLogging', 'Script log', 'bool', {}, 'Scripts\' errors and messages are written to Documents\\My Games\\Skyrim Special Edition\\Logs\\Script\\Papyrus.0.log.'),
        (M, 'Papyrus', 'bEnableTrace', 'Trace messages', 'bool', {}, 'Scripts\' Debug.Trace messages go into the log too (needs the log on).'),
        (M, 'Papyrus', 'bLoadDebugInformation', 'Line numbers', 'bool', {}, 'Errors in the log say which line of a script they came from. Loading scripts takes a little longer.'),
        (M, 'Papyrus', 'bEnableProfiling', 'Profiling', 'bool', {'default': '0'}, 'Lets scripts be timed with the console\'s profiling commands.'),
        (M, 'Papyrus', 'fUpdateBudgetMS', 'Time for scripts a frame (ms)', 'float', {'default': '1.2'}, 'How long scripts may run in each frame. Raising it does not make scripts reliable and can cost frame rate; Bethesda advises leaving it.'),
        (M, 'Papyrus', 'fExtraTaskletBudgetMS', 'Extra time for native calls (ms)', 'float', {'default': '1.2'}, 'How long a frame may spend on calls from scripts into the game.'),
        (M, 'Papyrus', 'fPostLoadUpdateTimeMS', 'Time for scripts after a load (ms)', 'float', {}, 'How long scripts get to run straight after a save is loaded, before you can play.'),
        (M, 'Papyrus', 'iMinMemoryPageSize', 'Script memory page, least (bytes)', 'int', {'default': '128'}, 'The smallest piece of memory a script\'s stack is given.'),
        (M, 'Papyrus', 'iMaxMemoryPageSize', 'Script memory page, most (bytes)', 'int', {'default': '512'}, 'The largest piece of memory a script\'s stack is given.'),
        (M, 'Papyrus', 'iMaxAllocatedMemoryBytes', 'Script memory before it slows (bytes)', 'int', {'default': '76800'}, 'Above this much stack memory the game gives scripts only the smallest pages; it isn\'t a hard limit.'),
    ]),
    ('Memory and loading', [
        (M, 'General', 'uExterior Cell Buffer', 'Outside cells kept in memory', 'int', {}, 'How many outdoor cells stay in memory. Goes with uGridsToLoad: (cells loaded + 1) squared.'),
        (M, 'General', 'uInterior Cell Buffer', 'Interiors kept in memory', 'int', {}, 'How many interior cells stay in memory after you leave them.'),
        (M, 'Archive', 'bLoadArchiveInMemory', 'Archives kept in memory', 'bool', {}, 'The archives named below are read into memory whole when the game starts.'),
        (M, 'Archive', 'sArchiveToLoadInMemoryList', 'Archives kept in memory', 'text', {}, 'The archives read into memory whole (with the setting above on).'),
        (M, 'Archive', 'sResourceArchiveList', 'Game archives', 'text', {}, 'The game\'s own .bsa archives, loaded before any plugin\'s. A missing one here makes the game lose meshes, textures or sounds.'),
        (M, 'Archive', 'sResourceArchiveList2', 'Game archives (more)', 'text', {}, 'Continues the list above.'),
        (M, 'Archive', 'bInvalidateOlderFiles', 'Loose files over archives', 'bool', {}, 'Loose files in Data always win over the same file in an archive. (The Special Edition already does this without it.)'),
        (M, 'Archive', 'sResourceDataDirsFinal', 'Folders read last', 'text', {}, ''),
        (M, 'HAVOK', 'fMaxTime', 'Physics step (s)', 'float', {'default': '0.0166'}, 'How much time one physics step covers: 1 / the frame rate the game runs at. Above 60 frames a second without changing it, things on shelves shake and fly off.'),
        (M, 'HAVOK', 'fMaxTimeComplex', 'Physics step, busy scenes (s)', 'float', {'default': '0.0333'}, 'The same when a lot is moving; usually twice the step above.'),
    ]),
]
del P, M


# ---------- where things are ----------

def folder():
    return os.environ.get('SKYFORGE_INI_FOLDER') or os.path.dirname(playtest.ini_path())


def _server():
    """The running server (run as a program it's __main__), for what's loaded: GD."""
    for name in ('server', '__main__'):
        m = sys.modules.get(name)
        if m is not None and hasattr(m, 'GD'):
            return m
    return None


def data_dir():
    """The game's Data folder: what's loaded in Skyforge, else wherever the game was found."""
    s = _server()
    gd = getattr(s, 'GD', None) if s else None
    if gd is not None and getattr(gd, 'data_dir', None):
        return gd.data_dir
    try:
        import gamedata
        return gamedata.find_data_dir()
    except Exception:                           # (no game found: the defaults just aren't known)
        return None


def config_path(name):
    """Where an SKSE plugin's settings file is: the file the game would use (through Mod Organizer's mods when
    that's the source), or None when the plugin isn't installed."""
    rel = next(c[1] for c in PLUGIN_CONFIGS if c[0] == name)
    own = os.environ.get('SKYFORGE_SKSE_FOLDER')
    if own:
        p = os.path.join(own, os.path.basename(rel))
        return p if os.path.isfile(p) else None
    s = _server()
    gd = getattr(s, 'GD', None) if s else None
    if gd is not None:
        try:
            p = gd.loose_path(rel.lower())
            if p:
                return p
        except Exception:
            pass
    d = data_dir()
    if d:
        p = os.path.join(d, rel)
        if os.path.isfile(p):
            return p
    return None


def path_of(name):
    if name in FILES:
        return os.path.join(folder(), name)
    if name in CONFIG_NAMES:
        return config_path(name)
    raise ValueError('%s isn\'t one of Skyrim\'s settings files.' % name)


def busy_reason():
    if playtest.game_running():
        return 'Skyrim is running: close it first (it writes these files itself when it closes).'
    if os.path.exists(playtest.RESTORE):
        return 'Play here has Skyrim.ini changed until the game closes: change settings after that.'
    return None


# ---------- reading: lines kept as they are ----------

def _load(path):
    """(lines, how it was written: {enc, bom, nl}) — utf-8 when it reads as that, else the Windows code page."""
    try:
        with open(path, 'rb') as fh:
            raw = fh.read()
    except OSError:
        return [], {'enc': 'utf-8', 'bom': False, 'nl': '\r\n'}
    bom = raw.startswith(b'\xef\xbb\xbf')
    if bom:
        raw = raw[3:]
    try:
        text, enc = raw.decode('utf-8'), 'utf-8'
    except UnicodeDecodeError:
        text, enc = raw.decode('cp1252', errors='replace'), 'cp1252'
    nl = '\r\n' if '\r\n' in text or '\n' not in text else '\n'
    return text.splitlines(), {'enc': enc, 'bom': bom, 'nl': nl, 'end': text.endswith(('\n', '\r'))}


_TOML_KEY = re.compile(r'^(\s*("[^"]*"|[A-Za-z0-9_.\- ]+?)\s*=\s*)(.*)$')


def _split_value(rest, mode):
    """(value, quoted, the space before it, the rest of the line after it: an inline comment kept as it was). mode:
    'ini' (the game's files: everything after = is the value), 'toml', 'plugin-ini' (# and ; start a comment)."""
    s = rest.lstrip()
    lead = rest[:len(rest) - len(s)]
    if mode == 'ini':
        return s.rstrip(), False, lead, s[len(s.rstrip()):]
    if s.startswith('"'):
        m = re.match(r'"((?:[^"\\]|\\.)*)"', s)
        if m:
            return m.group(1).replace('\\"', '"').replace('\\\\', '\\'), True, lead, s[m.end():]
    m = re.search(r'\s+#' if mode == 'toml' else r'\s+[#;]', s)
    if m:
        return s[:m.start()], False, lead, s[m.start():]
    return s.rstrip(), False, lead, s[len(s.rstrip()):]


def _parse(path, fmt='ini'):
    """[(section, [entry])], the lines, how it was written. entry: {key, value, n, head, lead, tail, quoted, help}."""
    lines, how = _load(path)
    toml = fmt == 'toml'
    sections, cur, notes = [], None, []
    for n, ln in enumerate(lines):
        st = ln.strip()
        if st.startswith('[') and ']' in st and not (toml and st.startswith('[[')):
            name = st[1:st.index(']')].strip()
            cur = (name, [])
            sections.append(cur)
            notes = []
            continue
        if not st:
            notes = []
            continue
        if st.startswith((';', '#')):
            notes.append(st.lstrip(';#').strip())
            continue
        if cur is None or '=' not in st:
            notes = []
            continue
        if toml:
            m = _TOML_KEY.match(ln)
            if not m:
                notes = []
                continue
            head, key, rest = m.group(1), m.group(2).strip().strip('"'), m.group(3)
        else:
            i = ln.index('=')
            head, key, rest = ln[:i + 1], ln[:i].strip(), ln[i + 1:]
        value, quoted, lead, tail = _split_value(rest, fmt)
        cur[1].append({'key': key, 'value': value, 'n': n, 'head': head, 'lead': lead, 'tail': tail,
                       'quoted': quoted, 'help': ' '.join(x for x in notes if x)})
        notes = []
    return sections, lines, how


def _values(sections):
    return {(s.lower(), e['key'].lower()): e for s, keys in sections for e in keys}


def game_defaults():
    """{'main': {(section, key): value}, 'prefs': {...}, 'presets': {name: {...}}, 'dir': game folder or None}: the
    game's own default files (Skyrim_Default.ini, Skyrim\\SkyrimPrefs.ini, Low/Medium/High/Ultra.ini)."""
    d = data_dir()
    gdir = playtest.game_dir(d) if d else None
    out = {'main': {}, 'prefs': {}, 'presets': {}, 'dir': gdir}
    if not gdir:
        return out

    def flat(p):
        secs = _parse(p)[0]
        return {(s.lower(), e['key'].lower()): e['value'] for s, keys in secs for e in keys}
    out['main'] = flat(os.path.join(gdir, 'Skyrim_Default.ini'))
    out['prefs'] = flat(os.path.join(gdir, 'Skyrim', 'SkyrimPrefs.ini'))
    for name in PRESETS:
        got = flat(os.path.join(gdir, name + '.ini'))
        if got:
            out['presets'][name] = got
    return out


def _kind_of(key, value):
    """The kind of a setting nobody catalogued, by the game's own naming (b on/off, i/u whole numbers, f decimals,
    s text) or, in an SKSE plugin's file, by what it holds."""
    v = (value or '').strip().lower()
    if v in ('true', 'false'):
        return 'bool'
    c = key[:1]
    if c == 'b' and v in ('0', '1', ''):
        return 'bool'
    if c in 'iu' and re.fullmatch(r'-?\d+', v or '0'):
        return 'int'
    if c == 'f' and re.fullmatch(r'-?\d+(\.\d*)?', v or '0'):
        return 'float'
    if re.fullmatch(r'-?\d+', v):
        return 'int'
    if re.fullmatch(r'-?\d+\.\d*', v):
        return 'float'
    return 'text'


def same(a, b):
    """Two values the game reads the same (1.0000 and 1, TRUE and true)."""
    if a is None or b is None:
        return a is b
    a, b = str(a).strip(), str(b).strip()
    if a.lower() == b.lower():
        return True
    on = {'1': 1, 'true': 1, '0': 0, 'false': 0}
    if a.lower() in on and b.lower() in on:
        return on[a.lower()] == on[b.lower()]
    try:
        return float(a) == float(b)
    except ValueError:
        return False


def _sound_names(rows):
    """[AudioMenu] fValN / uIDN: the game's volume sliders, each a sound category by form ID; named from the loaded
    game when it can be."""
    s = _server()
    gd = getattr(s, 'GD', None) if s else None
    ids = {r['key'][3:]: r for r in rows if r['section'].lower() == 'audiomenu' and r['key'].lower().startswith('uid')}
    for n, r in ids.items():
        r['help'] = ('The sound category volume slider %s of the game\'s Audio menu sets (a form ID, written in decimal; '
                     '0: none). The game fills it in itself.' % n)
    for r in rows:
        k = r['key'].lower()
        if r['section'].lower() != 'audiomenu' or not re.fullmatch(r'fval\d', k):
            continue
        idr = ids.get(k[4:])
        try:
            fid = int(idr['value']) if idr else 0
        except (TypeError, ValueError):
            fid = 0
        name = None
        if fid and gd is not None:
            try:
                name = (gd.name(fid) or gd.edid(fid) or '').lstrip('$') or None   # ($Music: the menu's own text key)
            except Exception:
                name = None
        if fid:
            r['label'] = 'Volume: %s' % name if name else 'Volume slider %s' % k[4:]
            r['help'] = ('A volume slider of the game\'s Audio menu: the sound category %08X%s (uID%s), 0 to 1.'
                         % (fid, ' (' + name + ')' if name else '', k[4:]))
            r['kind'], r['min'], r['max'], r['step'] = 'float', 0, 1, 0.05
        else:
            r['help'] = 'An unused volume slider of the game\'s Audio menu (its uID%s is 0).' % k[4:]


def read():
    """{files: [{name, path, exists, kind, title}], settings: [row], groups: [names], busy, folder, last_saved,
    defaults_from}. A row: {file (where it's written), section, key, label, group, kind, help, default, default_from,
    presets, found: [[file, value]], value, from, changed, popular, missing, catalogued, …}."""
    files, parsed = [], {}
    for name in FILES:
        path = os.path.join(folder(), name)
        secs, _lines, _how = _parse(path)
        parsed[name] = _values([(s, k) for s, k in secs if s.lower() not in HIDDEN_SECTIONS])
        files.append({'name': name, 'path': path, 'exists': os.path.exists(path), 'kind': 'game'})
    gd = game_defaults()
    defaults = {MAIN: gd['main'], PREFS: gd['prefs']}
    rows, seen = [], set()

    def found_in(sec, key):
        k = (sec.lower(), key.lower())
        return [[f, parsed[f][k]['value']] for f in FILES if k in parsed[f]]

    def build(home_file, sec, key, label, group, kind, extra, help_, catalogued):
        k = (sec.lower(), key.lower())
        seen.add(k)
        found = found_in(sec, key)
        in_file = {f: v for f, v in found}
        default, default_from = None, None
        if k in defaults.get(home_file, {}):
            default = defaults[home_file][k]
            default_from = 'Skyrim_Default.ini' if home_file == MAIN else 'the game\'s own SkyrimPrefs.ini'
        elif 'default' in extra:
            default, default_from = extra['default'], 'built in'
        presets = {p: v[k] for p, v in gd['presets'].items() if k in v} if home_file == PREFS else {}
        if CUSTOM in in_file and home_file != PREFS:
            value, src = in_file[CUSTOM], CUSTOM
        elif home_file in in_file:
            value, src = in_file[home_file], home_file
        elif CUSTOM in in_file:
            value, src = in_file[CUSTOM], CUSTOM
        else:
            value, src = default, None
        over = ''
        if CUSTOM in in_file and MAIN in in_file and home_file != PREFS and not same(in_file[CUSTOM], in_file[MAIN]):
            over = 'SkyrimCustom.ini (%s) wins over Skyrim.ini (%s).' % (in_file[CUSTOM], in_file[MAIN])
        elif CUSTOM in in_file and home_file == PREFS and PREFS in in_file:
            over = ('Also in SkyrimCustom.ini (%s): which of the two the game keeps for a SkyrimPrefs.ini setting isn\'t '
                    'documented.' % in_file[CUSTOM])
        row = dict({x: extra[x] for x in ('choices', 'min', 'max', 'step') if x in extra},
                   file=src if src == CUSTOM else home_file, home=home_file, section=sec, key=key, label=label,
                   group=group, kind=kind, help=help_, default=default, default_from=default_from, presets=presets,
                   found=found, value=value, src=src, over=over, missing=src is None, catalogued=catalogued,
                   popular=bool(extra.get('pop')))
        row['changed'] = src == CUSTOM or (src is not None and default is not None and not same(value, default))
        rows.append(row)
        return row

    for group, items in GROUPS:
        for fname, sec, key, label, kind, extra, help_ in items:
            # (one no file holds shows as not set: the game's built-in value, added to its file when given one)
            build(fname, sec, key, label, group, kind, extra, help_, True)
    # every other line of the three files (and of the game's default files) under its real name
    for fname in (MAIN, PREFS, CUSTOM):
        secs, _l, _h = _parse(os.path.join(folder(), fname))
        for s, entries in secs:
            if s.lower() in HIDDEN_SECTIONS:
                continue
            for e in entries:
                k = (s.lower(), e['key'].lower())
                if k in seen:
                    continue
                home_file = fname
                if fname == CUSTOM:             # (an override of a Skyrim.ini or SkyrimPrefs.ini line)
                    home_file = PREFS if (k in parsed[PREFS] or k in gd['prefs']) else (
                        MAIN if (k in parsed[MAIN] or k in gd['main']) else CUSTOM)
                build(home_file, s, e['key'], e['key'], '[%s]' % s, _kind_of(e['key'], e['value']), {}, '', False)
    _sound_names([r for r in rows if not r['catalogued']])
    groups = [g for g, _ in GROUPS]
    # SKSE plugins that change the game's program
    for name, rel, title, fmt in PLUGIN_CONFIGS:
        path = config_path(name)
        if not path:
            continue
        files.append({'name': name, 'path': path, 'exists': True, 'kind': 'plugin', 'title': title})
        groups.append(title)
        secs, _l, _h = _parse(path, fmt if fmt == 'toml' else 'plugin-ini')
        for s, entries in secs:
            for e in entries:
                kind = 'text' if e['quoted'] else _kind_of(e['key'], e['value'])
                rows.append({'file': name, 'home': name, 'section': s, 'key': e['key'], 'label': e['key'],
                             'group': title, 'kind': kind, 'help': e['help'], 'help_from': name if e['help'] else '',
                             'default': None, 'default_from': None, 'presets': {}, 'found': [[name, e['value']]],
                             'value': e['value'], 'src': name, 'over': '', 'missing': False, 'catalogued': False,
                             'popular': False, 'changed': False, 'plugin': title})
    sec_groups = sorted({r['group'] for r in rows if r['group'].startswith('[')}, key=str.lower)
    return {'files': files, 'settings': rows, 'groups': groups + sec_groups, 'busy': busy_reason(),
            'folder': folder(), 'last_saved': last_saved(), 'defaults_from': gd['dir'],
            'presets': [p for p in PRESETS if p in gd['presets']]}


# ---------- Put back: the files as they were before the last save (the owner, 29 Nov 2026: whatever's done by
# accident has a way back by hand) ----------
_BACKUP = re.compile(r'^(\d{4}-\d\d-\d\d \d{6}) (.+?\.(?:ini|toml))( \(wasn\'t there\))?$', re.I)


def _all_names():
    return FILES + CONFIG_NAMES


def last_saved():
    """The backups the last save made: {when: 'YYYY-MM-DD HHMMSS', files: [name…]}, or None."""
    keep = os.path.join(home.BACKUPS, 'ini')
    try:
        names = os.listdir(keep)
    except OSError:
        return None
    by = {}
    for n in names:
        m = _BACKUP.match(n)
        if m and m.group(2) in _all_names():
            by.setdefault(m.group(1), {})[m.group(2)] = bool(m.group(3))
    if not by:
        return None
    when = max(by)
    return {'when': when, 'files': sorted(by[when]), 'new': sorted(f for f, new in by[when].items() if new)}


def put_back():
    """Each file the last save changed put back as it was before it (the file as it is now kept in backups/ini first,
    as '<time> <name> (before put back)'); one the save made is moved there. {when, files}."""
    why = busy_reason()
    if why:
        raise ValueError(why)
    ls = last_saved()
    if not ls:
        raise ValueError('Skyforge hasn\'t saved Skyrim\'s settings yet: there\'s nothing to put back.')
    keep = os.path.join(home.BACKUPS, 'ini')
    stamp = time.strftime('%Y-%m-%d %H%M%S')
    for name in ls['files']:
        path = path_of(name)
        if not path:
            raise ValueError('%s isn\'t there any more (is its plugin still installed?).' % name)
        if os.path.exists(path):
            shutil.copy2(path, os.path.join(keep, '%s %s (before put back)' % (stamp, name)))
        if name in ls['new']:
            if os.path.exists(path):
                os.remove(path)
            home.replace(os.path.join(keep, '%s %s (wasn\'t there)' % (ls['when'], name)),
                      os.path.join(keep, '%s %s (wasn\'t there, put back)' % (ls['when'], name)))
            continue
        src = os.path.join(keep, '%s %s' % (ls['when'], name))
        with open(src, 'rb') as fh:
            data = fh.read()
        tmp = path + '.skyforge-tmp'
        with open(tmp, 'wb') as fh:
            fh.write(data)
        home.replace(tmp, path)
    return ls


# ---------- writing ----------

def _fmt(old, new, quoted=False):
    """A value written as the file had it: floats with as many decimals as the line had, true/false where the file
    says true/false, quotes kept."""
    new = str(new).strip()
    o = (old or '').strip()
    if o.lower() in ('true', 'false') and new.lower() in ('1', '0', 'true', 'false'):
        word = 'true' if new.lower() in ('1', 'true') else 'false'
        return word.upper() if o.isupper() else (word.title() if o[:1].isupper() else word)
    if quoted:
        return '"%s"' % new.replace('\\', '\\\\').replace('"', '\\"')
    if re.fullmatch(r'-?\d+\.\d+', o) and re.fullmatch(r'-?\d+(\.\d+)?', new):
        return '%.*f' % (len(o.split('.')[1]), float(new))
    return new


def _check(c):
    for x in ('section', 'key'):
        if not isinstance(c.get(x), str) or not c[x].strip():
            raise ValueError('A setting needs a section and a name.')
    v = c.get('value')
    if any('\n' in s or '\r' in s for s in (c['section'], c['key'], '' if v is None else str(v))):
        raise ValueError('A setting can\'t hold a line break.')
    if c['section'].strip().lower() in HIDDEN_SECTIONS:
        raise ValueError('[Bethesda.net] holds your account\'s IDs: Skyforge doesn\'t change it.')
    if c['file'] in CONFIG_NAMES and v is None:
        raise ValueError('Lines of an SKSE plugin\'s settings file aren\'t removed, only changed.')


def write(body):
    """body: {changes: [{file, section, key, value}]}; value None removes the line (back to the game's own value).
    Backs each file up first; returns {changed: [what changed]}."""
    why = busy_reason()
    if why:
        raise ValueError(why)
    by_file = {}
    for c in body.get('changes', []):
        if c.get('file') not in _all_names():
            raise ValueError('%s isn\'t one of Skyrim\'s settings files.' % c.get('file'))
        _check(c)
        by_file.setdefault(c['file'], []).append(c)
    done, plans = [], []
    stamp = time.strftime('%Y-%m-%d %H%M%S')
    for name, changes in by_file.items():
        path = path_of(name)
        if not path:
            raise ValueError('%s isn\'t installed.' % name)
        fmt = next((c[3] for c in PLUGIN_CONFIGS if c[0] == name), 'ini')
        fmt = 'toml' if fmt == 'toml' else ('plugin-ini' if name in CONFIG_NAMES else 'ini')
        sections, lines, how = _parse(path, fmt)
        n_done = len(done)
        index = _values(sections)
        adds, gone = {}, set()
        for c in changes:
            hit = index.get((c['section'].lower(), c['key'].lower()))
            if c.get('value') is None:
                if hit:
                    gone.add(hit['n'])
                    done.append('%s [%s] %s (removed: the game\'s own value)' % (name, c['section'], hit['key']))
                continue
            if hit:
                new = _fmt(hit['value'], c['value'], hit['quoted'])
                if new != (('"%s"' % hit['value']) if hit['quoted'] else hit['value']):
                    lines[hit['n']] = hit['head'] + hit['lead'] + new + hit['tail']
                    done.append('%s [%s] %s=%s' % (name, c['section'], hit['key'], new))
            else:
                if name in CONFIG_NAMES:
                    raise ValueError('%s has no %s in [%s].' % (name, c['key'], c['section']))
                adds.setdefault(c['section'], []).append('%s=%s' % (c['key'], str(c['value']).strip()))
                done.append('%s [%s] %s=%s (added)' % (name, c['section'], c['key'], c['value']))
        lines = [None if n in gone else ln for n, ln in enumerate(lines)]
        for sec, new_lines in adds.items():
            at = None
            for n, ln in enumerate(lines):
                if ln is not None and ln.strip().lower() == '[%s]' % sec.lower():
                    at = n + 1
                    while at < len(lines) and not (lines[at] or '').strip().startswith('['):
                        at += 1
                    while at > n + 1 and not (lines[at - 1] or '').strip():
                        at -= 1
                    break
            if at is None:
                lines += ['[%s]' % sec] + new_lines
            else:
                lines[at:at] = new_lines
        lines = [ln for ln in lines if ln is not None]
        text = how['nl'].join(lines) + (how['nl'] if how.get('end', True) else '')
        if n_done != len(done):                 # (a file nothing changes in is left alone, not even backed up)
            plans.append((name, path, (b'\xef\xbb\xbf' if how['bom'] else b'') + text.encode(how['enc'], errors='replace')))
    # (every change checked before anything is written: one refused leaves every file and the backups as they were)
    keep = os.path.join(home.BACKUPS, 'ini')
    if plans:
        os.makedirs(keep, exist_ok=True)
    for name, path, data in plans:
        if os.path.exists(path):
            shutil.copy2(path, os.path.join(keep, '%s %s' % (stamp, name)))
        else:
            open(os.path.join(keep, '%s %s (wasn\'t there)' % (stamp, name)), 'wb').close()
        tmp = path + '.skyforge-tmp'
        with open(tmp, 'wb') as f:
            f.write(data)
        home.replace(tmp, path)
    return {'changed': done}


def open_file(body):
    """One of the files in the program Windows opens it with (Notepad unless chosen otherwise)."""
    name = body.get('file')
    path = path_of(name)
    if not path or not os.path.isfile(path):
        raise ValueError('%s isn\'t there yet: Save a change to it first.' % name)
    if os.name == 'nt':
        os.startfile(path)                      # noqa (Windows only)
    else:
        import hostos
        hostos.detached(['xdg-open', path])
    return {'opened': path}


def post(path, body):
    """The server's POST routes for this module, or None when the path isn't one of them."""
    if path == '/api/gamesettings':
        return write(body)
    if path == '/api/gamesettings/putback':
        return put_back()
    if path == '/api/gamesettings/open':
        return open_file(body)
    return None
