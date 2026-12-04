// ---------- What a Record panel field is (the owner, 3 Dec 2026: What's this? "can't be used on all fields") ----------
// Every field's label gets a tooltip, which What's this? shows as its card: what the field does (FIELD_HELP, by
// '<TYPE>:<path>' first, then by path), then how a value of its kind is changed (KIND_HELP), then where it lies in
// the record (the subrecord tag xEdit and the Creation Kit's own files use), so a tutorial's names can be found here.
const FIELD_HELP = {
  EDID: 'The record\'s editor ID: the name scripts, the console and other tools know it by. Letters, digits and _ only, one a record.',
  FULL: 'The name the player sees in the game.',
  DESC: 'The text the player reads about it.',
  MODS: 'Alternate textures: a texture set laid on one shape of the model instead of its own textures (the CK\'s Model Data window), so one mesh can look several ways.',
  MDOB: "Menu display object: the model the magic menu shows turning beside it (the CK's Menu Display Object; none = the menu shows nothing there).",
  MO2S:'Alternate textures on this model: a texture set laid on one of its shapes instead of its own textures.',
  MO3S: 'Alternate textures on this model: a texture set laid on one of its shapes instead of its own textures.',
  MO4S: 'Alternate textures on this model: a texture set laid on one of its shapes instead of its own textures.',
  MO5S: 'Alternate textures on this model: a texture set laid on one of its shapes instead of its own textures.',
  'RACE:GNAM': 'Body part data: where the body can be hit, cut off or blown apart (the CK\'s Body Part Data).',
  'RACE:NAM4': 'The material its body is made of, for footsteps and hits.',
  'RACE:NAM5': 'The impact data set: what hits on this race look and sound like.',
  'RACE:NAM7': 'The effect played where a head is cut off.',
  'RACE:UNES': 'The equip slot its bare hands use.',
  'RACE:NAM8': 'The race whose face morphs this one uses.',
  'RACE:RNAM': 'The race whose armour models this one wears (armour made for that race fits it).',
  'RACE:WKMV': 'The movement type (speeds) used when walking, unless something else says otherwise.',
  'RACE:RNMV': 'The movement type used when running.',
  'RACE:SWMV': 'The movement type used when swimming.',
  'RACE:FLMV': 'The movement type used when flying.',
  'WATR:DNAM.flowscale': "Flowmap scale (SE): how big the flowing ripples are drawn over the flow map (the game's own water types all have 1). Older water types without it show 1 and get it only when it's changed.",
  'WATR:NAM5': "Flow normals texture (SE): the ripple texture moved along the flow map, a path under Data (the game's river waters use Textures\\Water\\RiverFlow.dds).",
  'WATR:FNAM.flags': "Enable flowmap: this water moves the way the cells' flow maps say (World › Water flow…); off, they're ignored. Blend normals: the flow ripples are blended with the water's ordinary ones. Update.esm's river waters have both on.",
  'RACE:SNMV': 'The movement type used when sneaking.',
  'RACE:SPMV': 'The movement type used when sprinting.',
  'QUST:CTDA': "Dialogue conditions (the CK's Quest Dialogue Conditions tab): every line of this quest's dialogue is said only while these hold, on top of its own conditions.",
  'QUST:NEXT': "Event conditions (the CK's Quest Data › Event conditions): when the Story Manager starts this quest from its event, these must hold. In the record they come after NEXT.",
  'QUST:ENAM.event': "The Story Manager event that can start this quest (the CK's Event on Quest Data): Script event for quests started by a script's SendStoryEvent, Change location, Actor dialogue…; None = started some other way.",
  'QUST:QTGL': "Text display globals: globals whose values the quest's journal and objective text may show, as <Global=Name> in the text.",
  'QUST:FLTR': 'The Object Window folder the CK files this quest under (a path such as Dungeons\\Hold). Only the editor uses it.',
  'RACE:ANAM': "The skeleton this race's bodies are built on (the CK's Body Data › Skeleton), a .nif under meshes. Changing it drops the file's old texture hashes, as a new model does.",
  'RACE:NAM3': "The behaviour graph (.hkx) that runs this race's animations (the CK's General Data › Behavior Graph), one for each sex.",
  'RACE:QNAM': "Equipment slots: the slots this race can equip into (EitherHand, LeftHand, RightHand, Voice…; the CK's General Data › Equip slots).",
  'RACE:ATKD': "Attack data (the CK's Attack Data tab): each attack by its animation event, with its damage ×, chance, angles, stagger, knockdown, recovery, stamina ×, flags, a spell cast with it and its attack-type keyword.",
  'NPC_:ATKD': "This character's own attacks (the CK's Attack Data on the actor), used instead of its race's when it has any (or its Attack race's).",
  'INFO:ONAM':"Audio output override: the sound output model this line is played through instead of the voice's usual one (radio, a voice from inside a helmet…). Set only on lines with the Audio output override flag.",
  'INFO:ENAM.hours': 'How long before this response can be said again, in game hours (the CK\'s Hours Until Reset; 0 = any time, at most 24).',
  'MESG:ITXT': 'The buttons the player picks from, in order: a script\'s ShowMessage gets the number of the one picked (0 for the first). A button with conditions shows only while they hold.',
  'BOOK:DESC': 'What the book says when it is read, with the game\'s own markup (<p>, <font>, [pagebreak]).',
  MODL: 'The mesh (.nif under meshes\\) drawn for it in the world.',
  'ARMO:MODL': 'The armour addons (ARMA) that draw it on a body, one for each race it fits.',
  MOD2: 'The mesh drawn when it lies on the ground, for a man.',
  MOD4: 'The mesh drawn when it lies on the ground, for a woman (empty: the man\'s).',
  OBND: 'The box round the model, used for placing and for what the game loads.',
  KWDA: 'Keywords: tags that perks, scripts, crafting and conditions look for (a weapon\'s type, a material, VendorItem…).',
  _rflags: 'The record\'s own flags (in its header): which ones a kind has differs.',
  'DATA.value': 'Its price in gold before the barter skill and perks.',
  'DATA.weight': 'Its weight in the inventory.',
  'DATA.damage': 'Base damage of a hit, before skill, perks and enchantments.',
  'DNAM.speed': 'How fast it swings or draws (1 is a sword\'s; more is faster).',
  'DNAM.reach': 'How far a hit reaches (1 is a sword\'s).',
  'DNAM.anim': 'Which animations it uses: one-handed sword, bow, staff…',
  'DNAM.skill': 'The skill that raises its damage and that using it trains.',
  'DNAM.stagger': 'How much a hit staggers the one hit.',
  'DNAM.rangemin': 'For bows and staffs: the nearest it is aimed at.',
  'DNAM.rangemax': 'For bows and staffs: the farthest it is aimed at.',
  'CRDT.crit': 'Extra damage of a critical hit.',
  'CRDT.critmult': 'How much more often than usual it makes a critical hit.',
  'CRDT.critspell': 'A spell cast on the one hit by a critical hit.',
  EITM: 'The enchantment it carries.',
  EAMT: 'How much enchantment charge it holds.',
  YNAM: 'The sound when it is picked up.',
  ZNAM: 'The sound when it is put down or dropped.',
  ETYP: 'Which hand or slot it is equipped in.',
  'WEAP:CNAM': 'A weapon this one copies its looks and data from (the game\'s enchanted copies use it).',
  'VNAM.level': 'How loud it is to people nearby when used (stealth).',
  INAM: 'The impact effects (sparks, blood, dust) when it hits each kind of material.',
  DEST: 'How it is damaged and destroyed: health, then stages with what each does.',
  'DNAM.rating': 'Armour rating ×100 (2000 = 20), before skill and perks.',
  'BOD2.slots': 'The body slots it covers: two things on one slot can\'t be worn together.',
  'BOD2.kind': 'Light armour, heavy armour or clothing: which skill and perks count.',
  'ARMO:RNAM': 'The race its look was made for (usually the default race).',
  'ARMO:TNAM': 'Armour this one is a copy of (enchanted versions use it).',
  'DATA.skill': 'For a book that teaches: the skill raised when it is first read.',
  'BOOK:DATA.flags': 'Whether it teaches a skill or a spell, can\'t be taken, is a note…',
  'DATA.type': 'Book or note (how it is drawn when read).',
  'BOOK:CNAM': 'The short line shown for it in the inventory.',
  'ENIT.value': 'Its price in gold.',
  'ENIT.flags': 'Food, medicine, poison… : how the game treats it.',
  EFID: 'Its magic effects: each with a size (magnitude), area and duration, and conditions of its own.',
  'SPIT.cost': 'Magicka it costs, when the flags say the cost is set by hand; otherwise the game works it out from the effects.',
  'SPIT.type': 'Spell, power, lesser power, ability, disease…',
  'SPIT.cast': 'Fire and forget, concentration, or constant effect.',
  'SPIT.delivery': 'On self, by touch, aimed, at a target actor or a target location.',
  'SPIT.charge': 'Seconds before it can be cast.',
  'SPIT.perk': 'The perk that halves its cost (Novice Destruction…).',
  'DATA.cost': 'The base magicka cost of the effect, before size, duration and skill.',
  'DATA.archetype': 'What the effect does: change a value, summon, light, invisibility, a script…',
  'MGEF:DATA.skill': 'The school of magic it belongs to.',
  'MGEF:ESCE': 'Counter effects: effects that cancel this one. An effect listed here ends it when it lands on the same target (the CK\'s Counter Effects).',
  'DATA.level': 'The lowest skill level to make it with (spell tomes and enchanting).',
  CTDA: 'Conditions: it applies only while every one of these holds (OR joins a condition to the next).',
  SNDD: 'Sounds of the effect: as it is drawn, charged, cast, while it lasts, on hit.',
  TCLT: 'Lines the player may say next, offered after this response.',
  ANAM: 'Who says it, when not set by conditions.',
};
const KIND_HELP = {
  text: 'Type and press Enter (Esc keeps the old).',
  int: 'A whole number: type it and press Enter.',
  float: 'A number: type it and press Enter.',
  enum: 'One of a list.',
  flags: 'On and off switches, each ticked or not.',
  rflags: 'On and off switches, each ticked or not.',
  fid: 'A link to another record: the name opens it, the search picks another, × leaves none. A record dragged from the Object Window can be dropped on it.',
  fids: 'Links to other records: a name opens it, × takes it out, Add (or a record dropped here) puts one in.',
  list: 'A list: each row changed in place, × takes a row out, Add puts one in.',
  conds: 'Conditions: one block each; + adds one.',
  model: 'Choose… picks a mesh of the game\'s, Import… brings in your own; the path can be typed.',
  color: 'Click the colour to pick another.',
};

function fieldTip(f, type){
  const what = FIELD_HELP[type + ':' + f.path] || FIELD_HELP[f.path] || FIELD_HELP[f.path.split('.')[0]] || '';
  const how = KIND_HELP[f.kind] || '';
  const tag = f.path.startsWith('_') ? '' : `${type} ${f.path.replace('.', ' › ')}`;
  return [what, how, tag && 'In the record: ' + tag].filter(Boolean).join('\n');
}

// (laid on the labels once a record is drawn: records.js recordPlain calls it)
function fieldTips(box, r){
  for (const row of box.querySelectorAll('.rp-row')){
    const x = row.querySelector('[data-n]');
    const lab = row.querySelector(':scope > span');
    if (!x || !lab || lab.title) continue;
    const f = r.plain[+x.dataset.n];
    if (f) lab.title = fieldTip(f, r.type), lab.classList.add('rp-lab');
  }
}
