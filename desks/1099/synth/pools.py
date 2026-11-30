"""Invented name pools. Disjoint sets: 1 for dev offices, 2/3/4/5/6 for the pass 1/2/3/4/5 held offices.
Never real people or clients. SSNs are 9XX (ITIN-range groups), EINs start with 98."""
FIRST = {
    1: ["Dana", "Rowan", "Imani", "Teodor", "Priya", "Joaquin", "Maren", "Ezekiel", "Linnea", "Oswin", "Yara", "Bram",
        "Celeste", "Darius", "Ingrid", "Kofi", "Liesel", "Matthias", "Noor", "Quentin", "Rosalind", "Soren", "Thea",
        "Ulric", "Vesna", "Wendell", "Xiomara", "Yusuf", "Zelda", "Anouk"],
    2: ["Agnieszka", "Bartholomew", "Cosima", "Desmond", "Elowen", "Fitzgerald", "Guadalupe", "Hollis", "Isadora",
        "Jasper", "Kalinda", "Leopold", "Marisol", "Nikolai", "Octavia", "Percival", "Rhiannon", "Sebastiano", "Tamsin",
        "Umberto", "Valentina", "Winslow", "Ximena", "Yannick", "Zinnia", "Ambrose", "Benedetta", "Cormac", "Delphine",
        "Evander"],
    3: ["Aurelio", "Brigid", "Calloway", "Dagny", "Emrys", "Fenella", "Gideon", "Henrike", "Ignatius", "Jolene",
        "Kasimir", "Lucinda", "Mordecai", "Nerissa", "Orrin", "Philippa", "Quillan", "Rosamund", "Stellan", "Tabitha",
        "Ulysses", "Verity", "Wilhelmina", "Xander", "Yolanda", "Zebedee", "Alaric", "Bettina", "Crispin", "Dorothea"],
    4: ["Anselm", "Briony", "Caspian", "Delphina", "Eamon", "Fiora", "Gwendolyn", "Hadrian", "Isolde", "Jareth",
        "Kerensa", "Lorcan", "Marguerite", "Niall", "Ottilie", "Peregrine", "Quintessa", "Rafferty", "Saoirse", "Tobias",
        "Una", "Vivienne", "Wystan", "Xanthe", "Yorick", "Zuleika", "Alastair", "Bronwen", "Cillian", "Damaris"],
    5: ["Ansgar", "Beatrix", "Corentin", "Dulcie", "Elric", "Florian", "Ginevra", "Halcyon", "Imogen", "Jethro",
        "Kestrel", "Leander", "Mirabel", "Nestor", "Ophira", "Pascal", "Romilly", "Sylvester", "Tamar", "Ursula",
        "Valentin", "Winifred", "Xavi", "Yseult", "Zephyrine", "Ambrosia", "Barnaby", "Clementine", "Dashiell", "Esme"],
    6: ["Arwen", "Bastian", "Calliope", "Dorian", "Eudora", "Faramond", "Greer", "Hesper", "Idris", "Juniper",
        "Kit", "Lysander", "Mabyn", "Nico", "Oriel", "Piran", "Roswitha", "Sabine", "Thaddeus", "Undine", "Vaughn",
        "Wren", "Xerxes", "Ysolde", "Zinovia", "Alard", "Blythe", "Cosmo", "Delwyn", "Elspeth"],
    7: ["Aldous", "Berengar", "Cerys", "Delia", "Dymphna", "Eustace", "Gervase", "Hyacinth", "Ivo", "Jessamy",
        "Kenelm", "Lettice", "Marius", "Ffion", "Osric", "Perdita", "Godric", "Hildred", "Saffron", "Isaura",
        "Jocasta", "Leofric", "Melisande", "Oswy", "Rohesia", "Zillah", "Anthea", "Benedick", "Cressida", "Drusilla"],
    8: ["Aldith", "Bertrand", "Coralie", "Dacre", "Edwina", "Fabian", "Gisela", "Horatio", "Ione", "Jerome", "Kezia",
        "Lucan", "Morwenna", "Norbert", "Olwen", "Prosper", "Rowena", "Silas", "Tamsyn", "Urien", "Viola", "Wilfred",
        "Yolande", "Zuriel", "Amabel", "Bevis", "Clarimond", "Digby", "Elfrida", "Fulke"],
    9: ['Dorelm', 'Briallen', 'Casimir', 'Elstow', 'Nevcott', 'Pelcott', 'Dorville', 'Honoria', 'Peldrey', 'Wilholm', 'Lazarus', 'Dormere', 'Nathaniel', 'Iskpike', 'Yarcott', 'Quenstow', 'Severin', 'Nevlowe', 'Ulrich', 'Zelholm', 'Berpike', 'Kelgrave', 'Lorville', 'Isknash', 'Benedikt', 'Morbeck', 'Kelington', 'Esmerelda', 'Halcott', 'Griselda'],
    10: ['Selley', 'Abnell', 'Jasock', 'Gilshaw', 'Yelhurst', 'Brinard', 'Norcroft', 'Undquist', 'Undley', 'Zanett', 'Gilock', 'Zanquist', 'Zanmore', 'Tamward', 'Lanley', 'Dunett', 'Ingcroft', 'Dunborne', 'Eldley', 'Tamley', 'Lanquist', 'Varmore', 'Eldock', 'Varley', 'Ingdale', 'Harrick', 'Gilley', 'Zanrick', 'Varshaw', 'Kinward'],
    11: ['Quoremby', 'Voskast', 'Clamennet', 'Quorane', 'Olvane', 'Pellisk', 'Haskisk', 'Clamemby', 'Quorival', 'Wythival', 'Gostober', 'Quorith', 'Murdast', 'Quoraunt', 'Olvemby', 'Voskorra', 'Wythober', 'Haskane', 'Dorvith', 'Skelisk', 'Voskory', 'Skelorra', 'Skelival', 'Threnith', 'Pellennet', 'Skelast', 'Murdith', 'Voskuck', 'Dorvuck', 'Clamober'],
    12: ['Fejizza', 'Fejesk', 'Ozmolde', 'Avreth', 'Ulvarn', 'Ixaarn', 'Nyroric', 'Fejulor', 'Ebreth', 'Ulvovan', 'Ixaanth', 'Kavovan', 'Fejolde', 'Avrarn', 'Nyreth', 'Ulveth', 'Nyrolde', 'Ebrarn', 'Nyrarn', 'Ozmoric', 'Ebrizza', 'Avranth', 'Rheesk', 'Tuzesk', 'Ixaesk', 'Tuzolde', 'Ebroric', 'Nyranth', 'Ebrolde', 'Ulvanth'],
    13: ['Lormith', 'Dravusk', 'Thalince', 'Pimmince', 'Pimmamb', 'Wendamb', 'Meclorly', 'Beskova', 'Pimmith', 'Gribamb', 'Jostadel', 'Pimmadel', 'Dravorly', 'Sornince', 'Sornusk', 'Wendorly', 'Lormusk', 'Vantusk', 'Vantamb', 'Wendadel', 'Vantova', 'Beskorly', 'Beskadel', 'Meclenn', 'Dravova', 'Meclova', 'Pimmova', 'Gribusk', 'Sornenn', 'Wendith'],  # round 10 (pass 12 only): new syllables, checked disjoint from sets 1-12
    14: ['Quoilith', 'Nertova', 'Yaspenn', 'Fulmamb', 'Broamusk', 'Cethorly', 'Dwilince', 'Haustadel', 'Pelmith', 'Ruyneova', 'Skelpamb', 'Torvenn', 'Wheskith', 'Zallova', 'Jorbusk', 'Micthenn', 'Oundorly', 'Pruskamb', 'Quoiladel', 'Nertith', 'Yaspova', 'Fulmince', 'Broamadel', 'Cethamb', 'Dwilova', 'Haustenn', 'Pelmusk', 'Ruyneath', 'Skelporly', 'Torvith'],  # pass 13: new syllables, checked disjoint from sets 1-13
    15: ['Halcombe', 'Flintora', 'Lyncheth', 'Dewpella', 'Shawen', 'Sarsenna', 'Coombrik', 'Wetherin', 'Gorseva', 'Barlewin', 'Foldric', 'Merewen', 'Chalketh', 'Harrowin', 'Sporrel', 'Quinlea', 'Tussocke', 'Brinketh', 'Overcombe', 'Swardin', 'Knappeth', 'Drayle', 'Bostalen', 'Hangeret', 'Yewcombe', 'Ribbold', 'Stipplen', 'Fairlinch', 'Oxdrove', 'Milkwell'],  # pass 14: new given names, checked disjoint from sets 1-14
    16: ['Saltera', 'Mersewin', 'Warthen', 'Gullfleet', 'Crewya', 'Gutwayn', 'Fleetora', 'Warpeth', 'Winelva', 'Samphirn', 'Reenith', 'Oozevic', 'Sluicen', 'Merseva', 'Cobbeth', 'Pightlen', 'Creeksyn', 'Wracklin', 'Foresha', 'Shinglem', 'Saltrey', 'Lavock', 'Spitwayn', 'Hornpea', 'Musselth', 'Sumpeth', 'Tidewin', 'Marshen', 'Rhyneth', 'Fentin'],  # pass 15: new given names, checked disjoint from sets 1-15
    17: ['Gryken', 'Clintora', 'Scarpath', 'Limekiln', 'Screeith', 'Paveth', 'Dryston', 'Ashlaren', 'Quarren', 'Bedding', 'Throughs', 'Copinge', 'Hearteth', 'Fondor', 'Lunette', 'Batteren', 'Joggleth', 'Parpen', 'Riserin', 'Soldeth', 'Tympan', 'Voussoir', 'Skeweth', 'Springer', 'Imposth', 'Abuteth', 'Pierwen', 'Spandrel', 'Haunche', 'Keyston'],  # pass 16: new given names, checked disjoint from sets 1-16
    18: ['Withya', 'Osierin', 'Creelen', 'Rodham', 'Bolteth', 'Skeinth', 'Wickerin', 'Rushen', 'Splinten', 'Hoopen', 'Randen', 'Skepen', 'Fathomen', 'Cleavea', 'Peelwin', 'Staveen', 'Truggeth', 'Bessom', 'Maulkin', 'Withey', 'Salixan', 'Basketin', 'Ribseth', 'Handleth', 'Twistora', 'Plaiten', 'Boundeth', 'Weavea', 'Canevin', 'Reedith'],  # pass 17: new given names, checked disjoint from sets 1-17
    19: ['Copein', 'Crownstape', 'Soundbow', 'Beadline', 'Lipmould', 'Clapperin', 'Headstay', 'Staywire', 'Slidereth', 'Sallyhole', 'Tenorath', 'Treblewin', 'Quinteth', 'Tiercea', 'Nobreth', 'Waistmould', 'Cannonswa', 'Argentin', 'Yokeirin', 'Wheelsole', 'Tollwin', 'Pealeth', 'Changea', 'Huntinbell', 'Coursewin', 'Bobmould', 'Singleath', 'Dodginga', 'Placebell', 'Leadend'],  # pass 18: new given names, checked disjoint from sets 1-18
    20: ['Galleryin', 'Cornicea', 'Astragal', 'Helicalwin', 'Dioptrin', 'Catoptrin', 'Fresnelath', 'Characteth', 'Occultin', 'Isophased', 'Groupflash', 'Sectored', 'Leadingin', 'Fairwayn', 'Buoyagea', 'Sparbuoy', 'Nunmark', 'Canmark', 'Bellbuoy', 'Whistlerin', 'Racona', 'Daymarketh', 'Loometh', 'Rangein', 'Landfallen', 'Seamarken', 'Watchroom', 'Servicewin', 'Mercurybath', 'Lensroom'],  # pass 19: new given names, checked disjoint from sets 1-19
    21: ['Composin', 'Chasein', 'Quoineth', 'Furniturea', 'Frisketwin', 'Tympaneth', 'Platenin', 'Impression', 'Inkslab', 'Brayereth', 'Galleyin', 'Composing', 'Sticketh', 'Regletwin', 'Furnitureb', 'Quoinwin', 'Chasebar', 'Bedplate', 'Railwin', 'Grippereth', 'Feedboard', 'Deliveryin', 'Flystick', 'Tympanwin', 'Frisketbar', 'Platenwin', 'Rollereth', 'Ductorin', 'Fountaineth', 'Oscillwin'],  # pass 20: new given names, checked disjoint from sets 1-20
    22: ['Yealmin', 'Liggers', 'Swayeth', 'Sparreth', 'Ligwood', 'Wattlein', 'Haelmin', 'Ridgewin', 'Cresteth', 'Eavesin', 'Gablewin', 'Aproneth', 'Skirtwin', 'Browin', 'Stulchwin', 'Yelmeth', 'Broachin', 'Sparhook', 'Ligrod', 'Swayrod', 'Coxcomb', 'Patternin', 'Flushwin', 'Crossrod', 'Ridgehook', 'Eavesrod', 'Gablehook', 'Apronrod', 'Skirtrod', 'Browrod'],  # pass 21: new given names, checked disjoint from sets 1-21
    23: ['Crozeth', 'Chimein', 'Bilgewin', 'Hoopin', 'Staveeth', 'Bungwin', 'Crozein', 'Canteth', 'Chimewin', 'Headin', 'Dowelin', 'Trusswin', 'Chimebar', 'Hoopeth', 'Stavewin', 'Bungeth', 'Crozebar', 'Bilgeeth', 'Cantwin', 'Headeth', 'Dowelwin', 'Trusseth', 'Chimegate', 'Hoopwin', 'Stavebar', 'Bungbar', 'Crozewin', 'Bilgebar', 'Cantbar', 'Headwin'],  # pass 22: new given names, checked disjoint from sets 1-22
    24: ['Cringlea', 'Leechwin', 'Cleweth', 'Tackwin', 'Boltropin', 'Grommetin', 'Seizeth', 'Hanksin', 'Slugwin', 'Thimbleth', 'Fairleada', 'Cleatwin', 'Belayeth', 'Halyardn', 'Sheetwin', 'Outhaula', 'Downhaula', 'Cringeth', 'Leechet', 'Clewbar', 'Tacketh', 'Boltwine', 'Grommeth', 'Seizinga', 'Hanketh', 'Slugeth', 'Thimblewin', 'Fairleeth', 'Cleateth', 'Belaywin'],  # pass 23: new given names, checked disjoint from sets 1-23
    25: ['Lucameth', 'Hurstwin', 'Quanteth', 'Tenterin', 'Mealflor', 'Spoutwin', 'Damselth', 'Hopperin', 'Millrinda', 'Stoneeth', 'Sackhoista', 'Shoeeth', 'Waterwin', 'Wheelath', 'Launderin', 'Penstocka', 'Tailracea', 'Headracea', 'Pitwheela', 'Walloweth', 'Greatspur', 'Lanthorna', 'Stonehatch', 'Tentera', 'Millstona', 'Damselin', 'Hoppereth', 'Quantwin', 'Hursteth', 'Lucamwin'],  # pass 24: new given names, checked disjoint from sets 1-24
    26: ['Escapeth', 'Palletwin', 'Fuseeth', 'Vergewin', 'Balancea', 'Springeth', 'Arborin', 'Barrelth', 'Clickwin', 'Ratcheth', 'Motionin', 'Cannoneth', 'Pinionwin', 'Escapein', 'Fuseewin', 'Vergeth', 'Palleteth', 'Balanceth', 'Springwin', 'Arborath', 'Barrelwin', 'Clicketh', 'Ratchewin', 'Motioneth', 'Cannonwin', 'Pinioneth', 'Trainwin', 'Fuseebar', 'Escapeath', 'Contratea'],  # pass 25: new given names, checked disjoint from sets 1-25
    27: ['Copebelory', 'Crookhaory', 'Lipringory', 'Waistliory', 'Crownstory', 'Canoneaory', 'Clapperory', 'Headstoory', 'Gudgeonory', 'Staybarory', 'Sliderhory', 'Sallyroory', 'Tenorwhory', 'Treblegory', 'Loamcorory', 'Cruckmoory', 'Stricklory', 'Spindleory', 'Halfmufory', 'Tuckpinory', 'Copebelane', 'Crookhaane', 'Lipringane', 'Waistliane', 'Crownstane', 'Canoneaane', 'Clapperane', 'Headstoane', 'Gudgeonane', 'Staybarane'],  # pass 26: new given names, checked disjoint from sets 1-26
    28: ['Gathermory', 'Marversory', 'Pontilrory', 'Gafferbory', 'Gloryhoory', 'Lehrtunory', 'Culletbory', 'Puntymaory', 'Blowpipory', 'Yokestaory', 'Crimpcaory', 'Mereseory', 'Pruntseory', 'Jackblaory', 'Paddlewory', 'Tweezerory', 'Diamondory', 'Batchhoory', 'Annealwory', 'Fritkilory', 'Gathermane', 'Marversane', 'Pontilrane', 'Gafferbane', 'Gloryhoane', 'Lehrtunane', 'Culletbane', 'Puntymaane', 'Blowpipane', 'Yokestaane'],  # pass 27: new given names, checked disjoint from sets 1-27
}
LAST = {
    1: ["Whitlock", "Ortega", "Banerjee", "Kowalczyk", "Ferreira", "Lindqvist", "Okafor", "Mbeki", "Hollingsworth",
        "Vasquez", "Delacroix", "Abernathy", "Nakamura", "Quarles", "Sandoval", "Thibodeaux", "Underhill", "Valdivia",
        "Winterbourne", "Yoshida", "Zamora", "Achterberg", "Bellweather", "Castellano", "Drummond", "Esterhazy",
        "Fairweather", "Galloway", "Haverford", "Ingersoll"],
    2: ["Pemberton", "Rasmussen", "Strickland", "Tolliver", "Uccello", "Vandermeer", "Wexford", "Yardley", "Zielinski",
        "Ashcombe", "Blackwood", "Crowther", "Dunmore", "Elsworth", "Featherstone", "Grimsby", "Hargreave", "Islington",
        "Jessop", "Kittredge", "Lockwood", "Mayhew", "Northcott", "Osgood", "Pryor", "Quimby", "Redfern", "Sedgwick",
        "Thornbury", "Upshaw"],
    3: ["Ashdown", "Birchall", "Cavendish", "Dalrymple", "Eversley", "Fothergill", "Greenhalgh", "Hepworth", "Inchcape",
        "Jellicoe", "Kingsbury", "Larkham", "Merriweather", "Nethercott", "Oakshott", "Pettigrew", "Quenby", "Rushworth",
        "Stainforth", "Tregarthen", "Uffington", "Varley", "Wolstenholme", "Yelverton", "Zouche", "Ainsworth", "Blenkinsop",
        "Calthorpe", "Dewhurst", "Entwistle"],
    4: ["Abernethy-Rowe", "Bellingham", "Carrothers", "Duckworth", "Elphinstone", "Fairbairn", "Gillingham", "Holloway",
        "Ironmonger", "Jessiman", "Kettlewell", "Lumsden", "Montgomery-Fife", "Nightingale", "Ormerod", "Pennycook",
        "Quartermain", "Ravensworth", "Shacklock", "Thistlewood", "Underwood", "Vavasour", "Wedderburn", "Yeoman",
        "Zetterlund", "Applegarth", "Brackenbury", "Coldwell", "Dunsmore", "Esterbrook"],
    5: ["Aldersey", "Broadbent", "Chisholm", "Dobbington", "Ellerby", "Fenwick", "Grisedale", "Hebblethwaite", "Illingworth",
        "Jagger", "Kirkbride", "Loxley", "Mottram", "Nuttall", "Oglethorpe", "Padgett", "Quayle", "Ridsdale", "Sowerby",
        "Tinsley", "Uttley", "Venables", "Whitworth", "Yarwood", "Zollner", "Ackroyd", "Birtwhistle", "Cragg",
        "Drinkwater", "Eckersley"],
    6: ["Arkwright", "Bramhall", "Coverdale", "Dimmock", "Eskdale", "Frobisher", "Garside", "Hawksworth", "Ingleby",
        "Jowett", "Kenworthy", "Lightfoot", "Micklethwaite", "Northrop", "Ollerenshaw", "Pickersgill", "Ramsbottom",
        "Scarisbrick", "Thackeray", "Unsworth", "Vickerman", "Wigglesworth", "Yeadon", "Zander", "Allonby", "Bottomley",
        "Cockcroft", "Dransfield", "Ellwood", "Fawcett"],
    7: ["Ackworth", "Bairstow", "Cartwright", "Cudworth", "Dearden", "Fairclough", "Gaukroger", "Higginbottom",
        "Isherwood", "Foulds", "Kershaw", "Lumb", "Marsden", "Nettleton", "Oddie", "Pilling", "Greenwood", "Shackleton",
        "Thwaite", "Umpleby", "Haigh", "Waddington", "Ibbotson", "Zouch", "Aspinall", "Barraclough", "Crabtree",
        "Dyson", "Emmott", "Firth"],
    8: ["Aspden", "Backhouse", "Cawthorne", "Dimbleby", "Earnshaw", "Fishwick", "Gledhill", "Holroyd", "Illsley",
        "Jowitt", "Keighley", "Liversidge", "Moorhouse", "Naylor", "Oxley", "Pogson", "Royston", "Smallwood",
        "Tattersall", "Uttridge", "Vause", "Whiteley", "Yewdall", "Zeal", "Atkinshaw", "Brearley", "Clegg",
        "Dewsbury", "Ecclestone", "Foxcroft"],
    9: ['Isknash-Fenlowe', 'Blackledge', 'Mordrey-Ulvforth', 'Kelington', 'Wilpike-Yarelm', 'Yarpike-Ulvowe', 'Greenhalgh-Pye', 'Haworth', 'Salwick-Orlmere', 'Jagger-Loom', 'Hallowe', 'Kelkirk', 'Mottershead', 'Torthorne', 'Roscott-Vespike', 'Pickles', 'Quarmby', 'Rawcliffe', 'Sutcliffe-Vane', 'Ulvowe', 'Halwick', 'Morgrave', 'Salington-Orlpike', 'Halpike', 'Orladine', 'Vesville', 'Dorholm', 'Dewhirst', 'Eastwood-Hale', 'Fawthrop'],
    10: ['Jasard-Varmore', 'Zanshaw-Yelborne', 'Abock-Wexrick', 'Falshaw', 'Radley-Bringate', 'Wexmore', 'Varnell', 'Corborne', 'Undwyn-Wexmore', 'Lanwyn', 'Eldrick', 'Brinborne', 'Norock-Dunock', 'Norwyn', 'Selwyn-Lanward', 'Undwyn', 'Marley', 'Dunquist', 'Penley-Tamard', 'Jasshaw', 'Lannell-Abard', 'Abmore', 'Yelton-Norhurst', 'Jasgate', 'Corborne-Marwyn', 'Jasett', 'Varcroft', 'Ingmore-Lanock', 'Harett', 'Undton'],
    11: ['Brevane-Friskival', 'Quoruck', 'Haskemby', 'Trasqemby-Quorast', 'Murdemby', 'Wythory', 'Gostemby-Haskaunt', 'Voskane', 'Gostane', 'Wythorra-Threnisk', 'Threnast', 'Olvober', 'Wythane-Quorory', 'Clamisk', 'Wythuck', 'Haskast-Gostival', 'Gostorra', 'Murdory', 'Clamuck-Friskennet', 'Brevennet', 'Olvaunt', 'Friskorra-Friskemby', 'Trasqane', 'Trasqith', 'Dorvemby-Skelennet', 'Trasqaunt', 'Brevemby', 'Threnemby-Clamith', 'Wythaunt', 'Friskuck'],
    12: ['Ulvizza-Avrimba', 'Ozmesk', 'Ozmulor', 'Zelesk', 'Yorovan', 'Yorolde', 'Tuzimba-Nyrovan', 'Rheolde', 'Avrulor', 'Ebrulor', 'Nyrimba', 'Tuzulor', 'Zelulor-Avrolde', 'Nyrizza', 'Ixaimba', 'Yorizza', 'Zelovan', 'Ebranth', 'Zelimba-Rheoric', 'Rhearn', 'Rheanth', 'Tuzoric', 'Fejoric', 'Tuzovan', 'Fejimba-Kavizza', 'Tuzarn', 'Tuzanth', 'Ozmizza', 'Zelolde', 'Kavimba'],
    13: ['Beskenn', 'Pimmorly', 'Jostamb', 'Thalenn', 'Lormova', 'Dravenn', 'Vantenn', 'Lormince', 'Sornorly', 'Thalith', 'Vantorly', 'Dravamb', 'Gribith', 'Lormorly', 'Jostith', 'Pimmusk', 'Meclusk', 'Thalorly', 'Thalamb', 'Carvadel', 'Jostorly', 'Dravadel', 'Sornadel-Beskince', 'Mecladel-Dravince', 'Lormamb-Sornova', 'Gribadel-Thaladel', 'Carvamb', 'Wendince', 'Meclamb', 'Dravith'],  # round 10 (pass 12 only): new syllables, checked disjoint from sets 1-12
    14: ['Wheskamb', 'Zallith', 'Jorbova', 'Micthorly', 'Oundamb', 'Pruskith', 'Quoilenn', 'Nertusk', 'Yaspamb', 'Fulmorly', 'Broamith', 'Cethova', 'Dwiladel', 'Haustova', 'Pelmenn', 'Ruyneusk', 'Skelpith', 'Torvadel', 'Wheskorly', 'Zallamb', 'Jorbith', 'Micthova', 'Oundenn', 'Pruskorly', 'Quoilusk', 'Nertadel', 'Yaspith', 'Fulmova', 'Broamenn', 'Cethith-Dwilusk'],  # pass 13: new syllables, checked disjoint from sets 1-13
    15: ['Flintbarrow', 'Chalkcombe', 'Dewpond', 'Lynchetfeld', 'Shawstead', 'Sarsden', 'Wetherleah', 'Gorsedown', 'Foldmere', 'Coombhurst', 'Sporwell', 'Tussockbank', 'Brinkbourne', 'Overlea', 'Swarden', 'Knapphill', 'Bostal', 'Hangerlea', 'Ribbank', 'Stippleton', 'Fairdrove', 'Oxleaze', 'Milkwellrow', 'Barleymere', 'Quinholt', 'Merebank', 'Draycombe', 'Yewleat', 'Harrowfold', 'Chalkpit'],  # pass 14: new surnames, checked disjoint from sets 1-14
    16: ['Salternbank', 'Merseholt', 'Warthfield', 'Gullcroft', 'Crewyard', 'Gutwayend', 'Fleetmarsh', 'Warpstead', 'Samphbank', 'Reenbank', 'Oozemere', 'Sluiceholt', 'Cobbwall', 'Pightlecroft', 'Creekend', 'Wrackbank', 'Foreshore', 'Shinglewick', 'Spitway', 'Hornleaze', 'Musselcroft', 'Sumpstead', 'Tideholt', 'Marshend', 'Rhynbank', 'Fentholt', 'Lammasbank', 'Winelmere', 'Brinewick', 'Lavockend'],  # pass 15: new surnames, checked disjoint from sets 1-15
    17: ['Grykebank', 'Clintfield', 'Scarpholt', 'Limecroft', 'Screelea', 'Paverow', 'Drystack', 'Ashlarbank', 'Quarnhold', 'Throughend', 'Copehill', 'Heartstone', 'Fondleaze', 'Lunettbank', 'Batterholt', 'Jogglecroft', 'Parpenlea', 'Riserbank', 'Soldcroft', 'Tympanholt', 'Vousbank', 'Skewleaze', 'Springholt', 'Impostbank', 'Abutcroft', 'Pierholt', 'Spandbank', 'Haunchlea', 'Keycroft', 'Clintend'],  # pass 16: new surnames, checked disjoint from sets 1-16
    18: ['Withybed', 'Osierholt', 'Creelbank', 'Rodcroft', 'Boltlea', 'Skeinholt', 'Wickerbank', 'Rushcroft', 'Splintholt', 'Hooplea', 'Randbank', 'Skepcroft', 'Fathomlea', 'Cleavholt', 'Peelbank', 'Stavecroft', 'Trugbank', 'Bessholt', 'Maulkcroft', 'Witheylea', 'Salixholt', 'Basketbank', 'Ribscroft', 'Handlelea', 'Twistholt', 'Plaitbank', 'Boundcroft', 'Weavholt', 'Canebank', 'Reedcroft'],  # pass 17: new surnames, checked disjoint from sets 1-17
    19: ['Copeyard', 'Crownholt', 'Soundbank', 'Beadcroft', 'Lipstead', 'Clapperholt', 'Headleah', 'Staybank', 'Slidercroft', 'Sallystead', 'Tenorholt', 'Treblebank', 'Quintcroft', 'Tierceholt', 'Nobstead', 'Waistcroft', 'Cannonbank', 'Argentholt', 'Yokestead', 'Wheelford', 'Tollcroft', 'Pealbank', 'Changeholt', 'Huntstead', 'Coursebank', 'Bobcroft', 'Singleholt', 'Dodgelea', 'Placeholt', 'Leadbank'],  # pass 18: new surnames, checked disjoint from sets 1-18
    20: ['Gallerybank', 'Corniceholt', 'Astragalcroft', 'Helicalstead', 'Dioptrholt', 'Catoptrbank', 'Fresnelcroft', 'Charactholt', 'Occultstead', 'Isophasebank', 'Groupcroft', 'Sectorholt', 'Leadingbank', 'Fairwayholt', 'Buoyagestead', 'Sparcroft', 'Nunholt', 'Canstead', 'Bellmarkholt', 'Whistlerbank', 'Raconholt', 'Daycroft', 'Loomholt', 'Rangestead', 'Landfallbank', 'Seamarkholt', 'Watchcroft', 'Servicebank', 'Mercuryholt', 'Lenscroft'],  # pass 19: new surnames, checked disjoint from sets 1-19
    21: ['Composholt', 'Chasebank', 'Quoincroft', 'Furnitureholt', 'Frisketstead', 'Pressholt', 'Platenbank', 'Impresscroft', 'Inkslabholt', 'Brayerbank', 'Galleyholt', 'Stickcroft', 'Regleholt', 'Quoinstead', 'Chasecroft', 'Bedplatholt', 'Railcroft', 'Gripperholt', 'Feedholt', 'Deliverybank', 'Flycroft', 'Pressstead', 'Frisketholt', 'Platenstead', 'Rollerholt', 'Ductorbank', 'Fountainholt', 'Oscillcroft', 'Galleybank', 'Stickholt'],  # pass 20: new surnames, checked disjoint from sets 1-20
    22: ['Yealmholt', 'Liggerbank', 'Swaycroft', 'Sparreholt', 'Ligwoodbank', 'Wattleholt', 'Haelmstead', 'Ridgecroft', 'Crestholt', 'Eavesbank', 'Gablecroft', 'Apronholt', 'Skirtstead', 'Browholt', 'Stulchcroft', 'Yelmbank', 'Broachholt', 'Sparhookbank', 'Ligrodholt', 'Swayrodcroft', 'Coxcombholt', 'Patternbank', 'Flushcroft', 'Crossrodholt', 'Ridgehookbank', 'Eavesrodholt', 'Gablehookcroft', 'Apronrodholt', 'Skirtrodbank', 'Browrodholt'],  # pass 21: new surnames, checked disjoint from sets 1-21
    23: ['Crozeholt', 'Chimebank', 'Bilgecroft', 'Hoopstead', 'Staveholt', 'Bungbank', 'Crozestead', 'Cantcroft', 'Chimeholt', 'Headbank', 'Dowelholt', 'Trussbank', 'Chimestead', 'Hoopcroft', 'Stavestead', 'Bungholt', 'Crozebank', 'Bilgeholt', 'Cantstead', 'Headcroft', 'Dowelbank', 'Trussholt', 'Chimecroft', 'Hoopbank', 'Staveyard', 'Bungstead', 'Crozecroft', 'Bilgestead', 'Cantbank', 'Headholt'],  # pass 22: new surnames, checked disjoint from sets 1-22
    24: ['Cringleholt', 'Leechbank', 'Clewcroft', 'Tackstead', 'Boltropeholt', 'Grommetbank', 'Seizeholt', 'Hankscroft', 'Slugstead', 'Thimbleholt', 'Fairleadbank', 'Cleatholt', 'Belaycroft', 'Halyardholt', 'Sheetbank', 'Outhaulcroft', 'Downhaulholt', 'Cringlebank', 'Leechcroft', 'Clewholt', 'Tackcroft', 'Boltwineholt', 'Grommetcroft', 'Seizestead', 'Hanksholt', 'Slugcroft', 'Thimblebank', 'Fairleadholt', 'Cleatbank', 'Belayholt'],  # pass 23: new surnames, checked disjoint from sets 1-23
    25: ['Lucamholt', 'Hurstbank', 'Quantcroft', 'Tenterholt', 'Mealbank', 'Spoutcroft', 'Damselholt', 'Hopperbank', 'Millrindholt', 'Stonebank', 'Sackhoistholt', 'Shoecroft', 'Waterholt', 'Wheelbank', 'Laundercroft', 'Penstockholt', 'Tailraceholt', 'Headracebank', 'Pitwheelholt', 'Wallowerbank', 'Greatspurholt', 'Lanternbank', 'Stonehatchholt', 'Tenterbank', 'Millstoneholt', 'Damselbank', 'Hopperholt', 'Quantbank', 'Hurstcroft', 'Lucambank'],  # pass 24: new surnames, checked disjoint from sets 1-24
    26: ['Escapeholt', 'Palletbank', 'Fuseecroft', 'Vergeholt', 'Balanceholt', 'Springbank', 'Arborcroft', 'Barrelholt', 'Clickbank', 'Ratchetholt', 'Motionbank', 'Cannonholt', 'Pinionbank', 'Escapebank', 'Fuseeholt', 'Vergebank', 'Palletholt', 'Balancebank', 'Overcoilholt', 'Arborholt', 'Barrelbank', 'Clickholt', 'Ratchetbank', 'Motionholt', 'Minutefrombank', 'Pinionholt', 'Trainholt', 'Fusebank', 'Escapecroft', 'Contrateholt'],  # pass 25: new surnames, checked disjoint from sets 1-25
    27: ['Copebellley', 'Crookhangley', 'Lipringley', 'Waistlineley', 'Crownstaffley', 'Canonearley', 'Clapperheadley', 'Headstockley', 'Gudgeonpinley', 'Staybarley', 'Sliderhornley', 'Sallyropeley', 'Tenorwheelley', 'Trebleguardley', 'Loamcoreley', 'Cruckmouldley', 'Strickleley', 'Spindlebellley', 'Halfmuffleley', 'Tuckpinionley', 'Copebellmoor', 'Crookhangmoor', 'Lipringmoor', 'Waistlinemoor', 'Crownstaffmoor', 'Canonearmoor', 'Clapperheadmoor', 'Headstockmoor', 'Gudgeonpinmoor', 'Staybarmoor'],  # pass 26: new surnames, checked disjoint from sets 1-26
    28: ['Gathermarley', 'Marverslabley', 'Pontilrodley', 'Gafferbenchley', 'Gloryholeley', 'Lehrtunnelley', 'Culletbinley', 'Puntymarkley', 'Blowpipeley', 'Yokestandley', 'Crimpcaneley', 'Mereseley', 'Pruntsealley', 'Jackbladeley', 'Paddlewoodley', 'Tweezerinley', 'Diamondmouldley', 'Batchhouseley', 'Annealwickley', 'Fritkilnley', 'Gathermarmoor', 'Marverslabmoor', 'Pontilrodmoor', 'Gafferbenchmoor', 'Gloryholemoor', 'Lehrtunnelmoor', 'Culletbinmoor', 'Puntymarkmoor', 'Blowpipemoor', 'Yokestandmoor'],  # pass 27: new surnames, checked disjoint from sets 1-27
}
TRADE = {
    1: ["Tile Works", "Painting", "Landscape Co", "IT Support", "Plumbing", "Electric", "Bookkeeping", "Design Studio",
        "Window Cleaning", "Courier", "HVAC Service", "Carpentry", "Photography", "Catering", "Signs"],
    2: ["Masonry", "Roofing", "Network Care", "Floor Finishing", "Pest Control", "Copywriting", "Locksmith",
        "Gutter Service", "Video Production", "Upholstery", "Tree Care", "Drywall", "Audio Visual", "Translation",
        "Sound Engineering"],
    3: ["Glass Repair", "Fencing", "Chimney Sweep", "Pool Service", "Bookbinding", "Piano Tuning", "Snow Removal",
        "Tailoring", "Data Recovery", "Mural Painting", "Bike Repair", "Paving", "Insulation", "Signage", "Survey"],
    4: ["Pressure Washing", "Kitchen Remodeling", "Stonework", "Irrigation", "Appliance Repair", "Event Rentals",
        "Junk Hauling", "Concrete", "Garage Doors", "Solar Install", "Septic Service", "Sign Painting", "Lettering",
        "Framing", "Bookkeeping Help"],
    5: ["Welding", "Saddlery", "Clock Repair", "Ironworks", "Boat Detailing", "Sail Repair", "Dock Building",
        "Stained Glass", "Engraving", "Cabinetry", "Plastering", "Tiling", "Bee Removal", "Tutoring", "Lighting Design"],
    6: ["Thatching", "Farrier Service", "Rug Restoration", "Kiln Repair", "Hedge Laying", "Organ Tuning",
        "Canvas Awnings", "Wood Turning", "Map Drawing", "Gilding", "Fly Tying", "Well Drilling", "Taxidermy",
        "Rope Making", "Bell Casting"],
    7: ["Cooperage", "Stone Walling", "Bookbindery", "Lamp Repair", "Harness Making", "Chair Caning", "Lead Lighting",
        "Wheel Truing", "Quilting", "Tinsmithing", "Rush Seating", "Signwriting", "Basket Weaving", "Clockwinding",
        "Pargeting"],
    8: ["Chimney Lining", "Slate Roofing", "Bell Ringing", "Barrel Vaulting", "Sash Window Repair",
        "Dry Stone Repair", "Gate Making", "Kite Making", "Mosaic Work", "Paper Marbling", "Pewter Casting",
        "Rope Splicing", "Spoon Carving", "Thatch Dressing", "Wheel Building"],
    9: ['Clock Mending', 'Drystone Walling', 'Thatch Repair', 'Spindle Turning', 'Mangle Fitting', 'Saddle Stitching', 'Lantern Making', 'Lime Plastering', 'Cartwheel Making', 'Coppice Work', 'Gutter Turning', 'Spindle Making', 'Bellows Turning', 'Kiln Firing', 'Lamp Restoration'],
    10: ['Anvil Making', 'Cask Turning', 'Bridle Repair', 'Anvil Restoring', 'Anvil Repair', 'Cask Restoring', 'Bobbin Repair', 'Quill Mending', 'Anvil Fitting', 'Tiller Repair', 'Bridle Fitting', 'Bobbin Mending', 'Bobbin Restoring', 'Anvil Mending', 'Bobbin Fitting'],
    11: ['Gazebo Servicing', 'Hourglass Varnishing', 'Astrolabe Regilding', 'Clockcase Servicing', 'Trellis Varnishing', 'Barometer Varnishing', 'Sextant Regilding', 'Spinet Varnishing', 'Barometer Calibrating', 'Astrolabe Calibrating', 'Sundial Regilding', 'Sundial Varnishing', 'Sextant Rebuilding', 'Gazebo Calibrating', 'Spinet Calibrating'],
    12: ['Orrery Polishing', 'Chronograph Polishing', 'Kaleidoscope Aligning', 'Theodolite Polishing', 'Theodolite Aligning', 'Chronograph Mounting', 'Orrery Mounting', 'Pantograph Polishing', 'Gyroscope Aligning', 'Metronome Polishing', 'Kaleidoscope Mounting', 'Orrery Aligning', 'Pantograph Mounting', 'Planisphere Aligning', 'Planisphere Mounting'],
    13: ['Carillon Voicing', 'Hygrometer Mending', 'Armillary Lacquering', 'Anemometer Mending', 'Tellurion Lacquering', 'Quadrant Voicing', 'Heliograph Mending', 'Zoetrope Lacquering', 'Clepsydra Mending', 'Stereoscope Voicing', 'Carillon Lacquering', 'Hygrometer Voicing', 'Quadrant Mending', 'Heliograph Lacquering', 'Zoetrope Mending'],  # round 10 (pass 12 only): new syllables, checked disjoint from sets 1-12
    14: ['Lock Sill Pointing', 'Towrope Serving', 'Paddle Leaf Hanging', 'Culvert Invert Packing', 'Winding Gear Oiling', 'Keelson Caulking', 'Stop Plank Planing', 'Balance Beam Scraping', 'Bywash Grate Setting', 'Tumble Bay Clearing', 'Clough Leaf Leathering', 'Pound Bank Turfing', 'Heel Post Wedging', 'Ground Paddle Roping', 'Staunch Sill Bedding'],  # pass 13: new trade names, checked disjoint from sets 1-13
    15: ['Flint Knapping', 'Chalk Pit Digging', 'Dewpond Lining', 'Lynchet Turfing', 'Shaw Coppicing', 'Sarsen Setting', 'Wether Folding', 'Gorse Clearing', 'Barley Stacking', 'Milk Well Drawing', 'Ox Drove Mending', 'Bostal Cutting', 'Hanger Felling', 'Fair Drove Hedging', 'Sheep Walk Grazing'],  # pass 14: new trade names, checked disjoint from sets 1-14
    16: ['Salt Pan Raking', 'Merse Grazing', 'Warth Banking', 'Gull Nest Clearing', 'Creek Sluicing', 'Fleet Dredging', 'Samphire Cutting', 'Reen Clearing', 'Ooze Spreading', 'Cobb Mending', 'Wrack Gathering', 'Spitway Marking', 'Mussel Bed Tending', 'Tide Gate Oiling', 'Marsh Wall Turfing'],  # pass 15: new trade names, checked disjoint from sets 1-15
    17: ['Dry Stone Walling', 'Lime Kiln Firing', 'Gryke Clearing', 'Clint Dressing', 'Scarp Cutting', 'Scree Banking', 'Ashlar Setting', 'Through Stone Laying', 'Coping Dressing', 'Hearting Packing', 'Batter Building', 'Parpen Setting', 'Voussoir Cutting', 'Skewback Dressing', 'Keystone Setting'],  # pass 16: new trade names, checked disjoint from sets 1-16
    18: ['Osier Cutting', 'Withy Stripping', 'Creel Binding', 'Rod Sorting', 'Bolt Bundling', 'Skein Winding', 'Wicker Weaving', 'Rush Plaiting', 'Splint Shaving', 'Hoop Bending', 'Skep Making', 'Trug Building', 'Bessom Tying', 'Handle Setting', 'Cane Binding'],  # pass 17: new trade names, checked disjoint from sets 1-17
    19: ['Cope Ramming', 'Crown Stapling', 'Tierce Beading', 'Lip Moulding', 'Head Staying', 'Slider Fitting', 'Sally Guiding', 'Tenor Tuning', 'Peal Changing', 'Bead Filing'],  # pass 18: new trades, checked disjoint from sets 1-18
    20: ['Gallery Coating', 'Cornice Gilding', 'Helical Winding', 'Dioptric Polishing', 'Character Timing', 'Buoy Mooring', 'Daymark Colouring', 'Watchroom Sighting', 'Racon Adjusting', 'Spar Coating'],  # pass 19: new trades, checked disjoint from sets 1-19
    21: ['Chase Locking', 'Quoin Tightening', 'Frisket Setting', 'Blanket Packing', 'Platen Dressing', 'Galley Sliding', 'Reglet Spacing', 'Gripper Timing', 'Ductor Setting', 'Fountain Filling'],  # pass 20: new trades, checked disjoint from sets 1-20
    22: ['Yealm Drawing', 'Ligger Fixing', 'Sway Binding', 'Reeding Setting', 'Reed Weaving', 'Peak Capping', 'Crest Cutting', 'Eaves Dressing', 'Broach Patterning', 'Stulch Packing'],  # pass 21: new trades, checked disjoint from sets 1-21
    23: ['Croze Cutting', 'Chime Fitting', 'Bilge Bending', 'Ring Driving', 'Stave Jointing', 'Bung Boring', 'Cant Raising', 'Lid Planing', 'Dowel Setting', 'Truss Tightening'],  # pass 22: new trades, checked disjoint from sets 1-22
    24: ['Cringle Splicing', 'Leech Roping', 'Clew Binding', 'Tack Seizing', 'Boltrope Stitching', 'Grommet Setting', 'Hank Sliding', 'Eyelet Serving', 'Fairlead Fitting', 'Cleat Fastening'],  # pass 23: new trades, checked disjoint from sets 1-23
    25: ['Lucam Framing', 'Hurst Gearing', 'Quant Dressing', 'Tentering Setting', 'Meal Flooring', 'Spout Lining', 'Damsel Fitting', 'Hopper Feeding', 'Millrind Cutting', 'Burr Facing'],  # pass 24: new trades, checked disjoint from sets 1-24
    26: ['Escape Cutting', 'Pallet Dressing', 'Fusee Winding', 'Verge Fitting', 'Poise Timing', 'Spring Tempering', 'Arbor Turning', 'Goinghook Fitting', 'Click Setting', 'Ratchet Cutting'],  # pass 25: new trades, checked disjoint from sets 1-25
    27: ['Bellcope Fettling', 'Clapper Forging', 'Headstock Joinery', 'Gudgeon Keying', 'Canonear Riveting', 'Loam Strickling', 'Bellframe Bolting', 'Sallyrope Whipping', 'Crownstaff Reaming', 'Lipring Chamfering'],  # pass 26: new trades, checked disjoint from sets 1-26
    28: ['Marver Rolling', 'Pontil Snapping', 'Lehr Annealing', 'Cullet Picking', 'Canework Pulling', 'Mouldblown Shaping', 'Glasscut Lapping', 'Frit Kilning', 'Batchhouse Mixing', 'Prunt Sealing'],  # pass 27: new trades, checked disjoint from sets 1-27
}
CORP_WORD = {
    1: ["Brightwater", "Copperline", "Fernhollow", "Graniteview", "Larkspur", "Mossbank", "Northgate", "Quillfeather",
        "Redcliff", "Silverbirch", "Tidewell", "Umbermoor"],
    2: ["Amberlake", "Bluestone", "Cinderfield", "Driftwood", "Elmcrest", "Foxglove", "Gullwing", "Hawthorne",
        "Ironwood", "Juniper Ridge", "Kestrel", "Lanternfish"],
    3: ["Alderbrook", "Briarwood", "Coldharbour", "Dovecote", "Eastwater", "Fallowfield", "Glenmere", "Heathermoor",
        "Ivybridge", "Kingfisher", "Lowmoor", "Mistletoe"],
    4: ["Aspenwood", "Blackthorn", "Clearspring", "Dunmere", "Emberly", "Foxhollow", "Graystone", "Hartwell",
        "Inkwell", "Juniperhill", "Kinloch", "Larkmoor"],
    5: ["Ashgrove", "Bellhaven", "Corbridge", "Deepwater", "Elderfield", "Farthingale", "Greywater", "Hollyfield",
        "Islemere", "Kingsmead", "Lindenmoor", "Merrowby"],
    6: ["Ambergate", "Brackenfold", "Cloudberry", "Dappledown", "Eelbrook", "Flintmere", "Gorsefield", "Harebell",
        "Inglenook", "Jessamine", "Kittiwake", "Lowmarsh"],
    7: ["Alderwick", "Burnside", "Coldstream", "Dunlin", "Eastbrook", "Fernlea", "Gannet", "Heronsgate", "Saltcote",
        "Quillmoor", "Kestrelmoor", "Lapwing"],
    8: ["Ashbury", "Bramblecote", "Coldwater", "Dunnock", "Elmhurst", "Fieldfare", "Goldcrest", "Hazelmere",
        "Ironbridge", "Kingsweir", "Linnetfold", "Moorcroft"],
    9: ['Amberleigh', 'Brackenridge', 'Cindermoor', 'Dewbank', 'Emberwick', 'Foxglen', 'Fenadine', 'Morthorne', 'Ivyholt', 'Juniper Fold', 'Kingfisher Vale', 'Berrith'],
    10: ['Brinnell', 'Pengate', 'Harrick', 'Gildale', 'Corward', 'Varmore', 'Corett', 'Wexton', 'Cornell', 'Undward', 'Lanhurst', 'Falett'],
    11: ['Threnorra', 'Wythennet', 'Voskennet', 'Clamival', 'Olvuck', 'Murduck', 'Skeluck', 'Dorvennet', 'Murdaunt', 'Wythast', 'Threnennet', 'Pellemby'],
    12: ['Yorimba', 'Ulvoric', 'Fejanth', 'Rheizza', 'Rheeth', 'Zeloric', 'Ixaolde', 'Ozmeth', 'Zelizza', 'Ozmanth', 'Ebrovan', 'Rheimba'],
    13: ['Carvorly', 'Meclince', 'Carvenn', 'Sornith', 'Carvova', 'Gribince', 'Beskusk', 'Beskith', 'Lormenn', 'Vantadel', 'Wendova', 'Gribova'],  # round 10 (pass 12 only): new syllables, checked disjoint from sets 1-12
    14: ['Haustroil', 'Pelmwent', 'Ruynesk', 'Dwilquern', 'Cethholt', 'Broamholt', 'Fulmwick', 'Nertshaw', 'Yaspmere', 'Zallwick', 'Jorbholt', 'Micthshaw'],  # pass 13: new syllables, checked disjoint from sets 1-13
    15: ['Pitwether', 'Turfcombe', 'Pondlinch', 'Coppicen', 'Stonesar', 'Foldshaw', 'Gorselin', 'Stackbar', 'Drewmilk', 'Droveox', 'Cutbost', 'Fellhang'],  # pass 14: new corp words, checked disjoint from sets 1-14
    16: ['Brinefleet', 'Warthcove', 'Gutreef', 'Sluicefen', 'Oozecobb', 'Wrackmere', 'Spitgull', 'Hornsump', 'Musselreen', 'Tidepight', 'Marshwin', 'Rhynsalt'],  # pass 15: new corp words, checked disjoint from sets 1-15
    17: ['Grykewall', 'Clintlime', 'Scarpkiln', 'Screestack', 'Ashlarquarn', 'Throughcope', 'Heartfond', 'Batterjogg', 'Parpenrise', 'Tympvous', 'Skewspring', 'Abutpier'],  # pass 16: new corp words, checked disjoint from sets 1-16
    18: ['Withyosier', 'Creelrod', 'Boltskein', 'Wickerrush', 'Splinthoop', 'Randskep', 'Fathomcleave', 'Peelstave', 'Trugbess', 'Maulkwithe', 'Salixrib', 'Twistplait'],  # pass 17: new corp words, checked disjoint from sets 1-17
    19: ['Copecrown', 'Soundbead', 'Lipclapper', 'Slidersally', 'Tenortreble', 'Quinttierce', 'Waistcannon', 'Argentyoke', 'Wheeltoll', 'Pealchange', 'Huntcourse', 'Bobplace'],  # pass 18: new corp stems, checked disjoint from sets 1-18
    20: ['Gallerycornice', 'Astragalhelix', 'Dioptrcatoptr', 'Fresnelcharact', 'Occultisophase', 'Groupsector', 'Leadingfairway', 'Buoyagespar', 'Nuncanmark', 'Bellwhistler', 'Raconday', 'Loomrange'],  # pass 19: new corp stems, checked disjoint from sets 1-19
    21: ['Composchase', 'Quoinfurniture', 'Friskettympan', 'Platenimpress', 'Inkbrayer', 'Galleyreglet', 'Chasebedplate', 'Railgripper', 'Feeddelivery', 'Flypress', 'Rollerductor', 'Fountainoscill'],  # pass 20: new corp stems, checked disjoint from sets 1-20
    22: ['Yealmligger', 'Swayspar', 'Ligwattle', 'Haelmridge', 'Cresteaves', 'Gableapron', 'Skirtbrow', 'Stulchyelm', 'Broachspar', 'Ligsway', 'Coxpattern', 'Flushcross'],  # pass 21: new corp stems, checked disjoint from sets 1-21
    23: ['Crozechime', 'Bilgehoop', 'Stavebung', 'Crozecant', 'Chimehead', 'Doweltruss', 'Hoopstave', 'Bungcroze', 'Bilgecant', 'Headoweling', 'Trusschime', 'Stavehoop'],  # pass 22: new corp stems, checked disjoint from sets 1-22
    24: ['Cringleleech', 'Clewtack', 'Boltgrommet', 'Seizehank', 'Slugthimble', 'Fairleadcleat', 'Belayhalyard', 'Sheetouthaul', 'Downhaulcringle', 'Leechclew', 'Tackbolt', 'Grommetseize'],  # pass 23: new corp stems, checked disjoint from sets 1-23
    25: ['Lucamhurst', 'Quanttenter', 'Mealspout', 'Damselhopper', 'Millrindstone', 'Sackhoistshoe', 'Waterwheel', 'Launderpenstock', 'Tailracehead', 'Pitwallower', 'Greatlantern', 'Stonehatchmill'],  # pass 24: new corp stems, checked disjoint from sets 1-24
    26: ['Escapepallet', 'Fuseeverge', 'Balancearbor', 'Springbarrel', 'Clickratchet', 'Motioncannon', 'Piniontrain', 'Escapefusee', 'Palletverge', 'Balanceclick', 'Arborratchet', 'Cannonpinion'],  # pass 25: new corp stems, checked disjoint from sets 1-25
    27: ['Copecrook', 'Lipwaist', 'Crowncanon', 'Clapperstock', 'Gudgeonstay', 'Sallytenor', 'Treblecore', 'Loamstrickle', 'Halfspindle', 'Cruckpinion', 'Bellcopestead', 'Tenorloam'],  # pass 26: new corp stems, checked disjoint from sets 1-26
    28: ['Gatherpontil', 'Marverlehr', 'Gloryjack', 'Culletpunty', 'Yokecrimp', 'Meresprunt', 'Paddletweeze', 'Batchfrit', 'Annealmarver', 'Blowyoke', 'Lehrcullet', 'Pontilglory'],  # pass 27: new corp stems, checked disjoint from sets 1-27
}
STREETS = {
    1: ["Bramble Ridge Rd", "Heron Cove Ln", "Old Mill Bottom Rd", "Saltmeadow Ct", "Kettle Pond Dr", "Quarry View Ave",
        "Larch Hollow Way", "Tidewater Pl", "Gristmill Ter", "Oyster Shell Rd"],
    2: ["Wren Hollow Rd", "Chalkstone Ave", "Marsh Hawk Ln", "Cedar Gap Ct", "Ferry Point Dr", "Lamplighter Way",
        "Stoneleigh Pl", "Bayberry Ter", "Copper Kettle Rd", "Sandpiper Cir"],
    3: ["Thistle Down Rd", "Wicket Gate Ln", "Pebble Brook Ct", "Kiln Yard Ave", "Fiddlehead Way", "Orchard Spur Dr",
        "Rookery Pl", "Weathervane Ter", "Millrace Rd", "Ploverfield Cir"],
    4: ["Heathcliff Rd", "Tanager Ln", "Old Forge Ct", "Lantern Hill Ave", "Brambleton Way", "Willet Cove Dr",
        "Saddlebrook Pl", "Foxtail Ter", "Granary Rd", "Kingsbridge Cir"],
    5: ["Moorhen Rd", "Ploughshare Ln", "Weir Gate Ct", "Tannery Ave", "Hayloft Way", "Oxbow Dr", "Ropewalk Pl",
        "Cooper Yard Ter", "Wheelwright Rd", "Lockkeeper Cir"],
    6: ["Thimble Rd", "Coracle Ln", "Bellrope Ct", "Furrow Ave", "Hopkiln Way", "Wattle Dr", "Spindle Pl",
        "Flaxmill Ter", "Coppice Rd", "Turnstile Cir"],
    7: ["Cooperage Rd", "Lapwing Ln", "Millrace Ct", "Tithe Barn Ave", "Packhorse Way", "Sheepwash Dr", "Dovecot Pl",
        "Malthouse Ter", "Stile Rd", "Drovers Cir"],
    8: ["Ropery Rd", "Tollgate Ln", "Wharfside Ct", "Haybarn Ave", "Smithy Way", "Cobbler Dr", "Lynchgate Pl",
        "Sawpit Ter", "Kilnhouse Rd", "Fieldgate Cir"],
    9: ['Tannery Row', 'Weavers Walk', 'Ostler Ct', 'Malthouse Ln', 'Salpike Walk', 'Ferrier Way', 'Chandler Pl', 'Glover St', 'Mercer Ave', 'Fuller Dr'],
    10: ['Corcroft Ln', 'Radett Way', 'Selard Ct', 'Zanwyn Ln', 'Lanrick Ln', 'Corford Walk', 'Harnell Ct', 'Falock Pl', 'Gilton Ct', 'Kinquist Ln'],
    11: ['Friskory Ln', 'Dorvisk Way', 'Dorvival Ct', 'Gostith Walk', 'Olvisk Pl', 'Murdisk Row', 'Brevisk Cir', 'Pellast Ter', 'Brevith Ln', 'Skelemby Way'],
    12: ['Avroric Row', 'Kavoric Row', 'Rheovan Walk', 'Ixaeth Pl', 'Ebrimba Pl', 'Avresk Row', 'Ixaovan Ct', 'Ulvesk Ct', 'Kavarn Cir', 'Avrizza Ter'],
    13: ['Meclith Close', 'Thalova Rise', 'Beskamb Mews', 'Jostusk Wynd', 'Sornamb Brow', 'Vantith Close', 'Wendusk Rise', 'Pimmenn Mews', 'Carvusk Wynd', 'Griborly Brow'],  # round 10 (pass 12 only): new syllables, checked disjoint from sets 1-12
    14: ['Quoilith Close', 'Nertova Rise', 'Yaspenn Mews', 'Fulmamb Wynd', 'Broamusk Brow', 'Cethorly Close', 'Dwilince Rise', 'Haustadel Mews', 'Pelmith Wynd', 'Ruyneova Brow'],  # pass 13: new syllables, checked disjoint from sets 1-13
    15: ['Halcombe Lane', 'Flintora Walk', 'Lyncheth Row', 'Dewpella Close', 'Shawen Rise', 'Sarsenna Yard', 'Coombrik Mews', 'Wetherin Bank', 'Gorseva Hill', 'Foldric Gate'],  # pass 14: new streets, checked disjoint from sets 1-14
    16: ['Saltera Lane', 'Mersewin Walk', 'Warthen Row', 'Gullfleet Close', 'Crewya Rise', 'Gutwayn Yard', 'Fleetora Mews', 'Warpeth Bank', 'Winelva Hill', 'Reenith Gate'],  # pass 15: new streets, checked disjoint from sets 1-15
    17: ['Gryken Lane', 'Clintora Walk', 'Scarpath Row', 'Limekiln Close', 'Screeith Rise', 'Paveth Yard', 'Dryston Mews', 'Ashlaren Bank', 'Quarren Hill', 'Bedding Gate'],  # pass 16: new streets, checked disjoint from sets 1-16
    18: ['Withya Lane', 'Osierin Walk', 'Creelen Row', 'Rodham Close', 'Bolteth Rise', 'Skeinth Yard', 'Wickerin Mews', 'Rushen Bank', 'Splinten Hill', 'Hoopen Gate'],  # pass 17: new streets, checked disjoint from sets 1-17
    19: ['Copein Lane', 'Crownstape Walk', 'Soundbow Row', 'Beadline Close', 'Lipmould Rise', 'Clapperin Yard', 'Headstay Mews', 'Staywire Bank', 'Slidereth Hill', 'Sallyhole Gate'],  # pass 18: new streets, checked disjoint from sets 1-18
    20: ['Galleryin Walk', 'Cornicea Row', 'Astragal Close', 'Helicalwin Rise', 'Dioptrin Yard', 'Catoptrin Mews', 'Fresnelath Bank', 'Characteth Hill', 'Occultin Gate', 'Isophased Lane'],  # pass 19: new streets, checked disjoint from sets 1-19
    21: ['Composin Lane', 'Chasein Walk', 'Quoineth Row', 'Furniturea Close', 'Frisketwin Rise', 'Tympaneth Yard', 'Platenin Mews', 'Inkslab Bank', 'Brayereth Hill', 'Galleyin Gate'],  # pass 20: new streets, checked disjoint from sets 1-20
    22: ['Yealmin Lane', 'Liggers Walk', 'Swayeth Row', 'Sparreth Close', 'Ligwood Rise', 'Wattlein Yard', 'Haelmin Mews', 'Ridgewin Bank', 'Cresteth Hill', 'Eavesin Gate'],  # pass 21: new streets, checked disjoint from sets 1-21
    23: ['Crozeth Lane', 'Chimein Walk', 'Bilgewin Row', 'Hoopin Close', 'Staveeth Rise', 'Bungwin Yard', 'Crozein Mews', 'Canteth Bank', 'Chimewin Hill', 'Headin Gate'],  # pass 22: new streets, checked disjoint from sets 1-22
    24: ['Cringlea Lane', 'Leechwin Walk', 'Cleweth Row', 'Tackwin Close', 'Boltropin Rise', 'Grommetin Yard', 'Seizeth Mews', 'Hanksin Bank', 'Slugwin Hill', 'Thimbleth Gate'],  # pass 23: new streets, checked disjoint from sets 1-23
    25: ['Lucameth Lane', 'Hurstwin Walk', 'Quanteth Row', 'Tenterin Close', 'Mealflor Rise', 'Spoutwin Yard', 'Damselth Mews', 'Hopperin Bank', 'Millrinda Hill', 'Stoneeth Gate'],  # pass 24: new streets, checked disjoint from sets 1-24
    26: ['Escapeth Lane', 'Palletwin Walk', 'Fuseeth Row', 'Vergewin Close', 'Balancea Rise', 'Springeth Yard', 'Arborin Mews', 'Barrelth Bank', 'Clickwin Hill', 'Ratcheth Gate'],  # pass 25: new streets, checked disjoint from sets 1-25
    27: ['Copebelory Lane', 'Crookhaory Walk', 'Lipringory Row', 'Waistliory Close', 'Crownstory Rise', 'Canoneaory Yard', 'Clapperory Mews', 'Headstoory Bank', 'Gudgeonory Hill', 'Staybarory Gate'],  # pass 26: new streets, checked disjoint from sets 1-26
    28: ['Gathermory Lane', 'Marversory Walk', 'Pontilrory Row', 'Gafferbory Close', 'Gloryhoory Rise', 'Lehrtunory Yard', 'Culletbory Mews', 'Puntymaory Bank', 'Blowpipory Hill', 'Yokestaory Gate'],  # pass 27: new streets, checked disjoint from sets 1-27
}
TOWNS = [("Pasadena", "21122"), ("Glen Burnie", "21061"), ("Severna Park", "21146"), ("Arnold", "21012"),
         ("Crofton", "21114"), ("Odenton", "21113"), ("Essex", "21221"), ("Linthicum", "21090"),
         ("Towson", "21204"), ("Catonsville", "21228"), ("Parkville", "21234"), ("Dundalk", "21222")]
# invented towns (round 5): used by name set 8 on, by dev offices built with --towns invented, and by the demo.
# Sets 1-7 keep TOWNS above so sealed passes regenerate byte for byte.
TOWNS_INVENTED = [("Quillhaven", "21197"), ("Marrowfield", "21188"), ("Brindlecote", "21179"), ("Harrowmere", "21169"),
                  ("Fennimore Cross", "21159"), ("Oakhollow", "21149"), ("Saltreach", "21139"), ("Wickersham Mill", "21129"),
                  ("Tallowby", "21119"), ("Grindlewood", "21109"), ("Copperbeck", "21099"), ("Lanternby", "21089")]
FORBIDDEN = {"boyd", "miranda", "charlotte", "victor", "chris", "christopher"}
