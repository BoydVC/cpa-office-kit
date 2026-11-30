"""Invented households, employers and institutions. Identifiers sit in ranges that are never issued:
SSNs are 9XX-00-XXXX (area 9xx and group 00 are both never valid for an SSN or ITIN) and EINs use prefix 00."""
import random

FIRST = ["Marisol", "Teodor", "Ainsley", "Bram", "Kesi", "Ottilie", "Rafferty", "Signe", "Calloway", "Junia",
         "Lorcan", "Priyanka", "Wendeline", "Osric", "Thandie", "Corwin", "Isolde", "Dmitri", "Anouk", "Fenwick",
         "Liesel", "Matthias", "Noor", "Orla", "Percival", "Quinlan", "Rosalind", "Saoirse", "Tobiah", "Ulla",
         "Vesna", "Wynn", "Yusra", "Zoltan", "Beatrix", "Cassius", "Delphine", "Emrys", "Florian", "Greer",
         "Hollis", "Ines", "Jarrah", "Kaito", "Leopold", "Mireille", "Nikolai", "Odessa", "Petra", "Rhiannon"]
LAST = ["Varga", "Lindqvist", "Okafor", "Pemberton", "Castellano", "Huxtable", "Moravec", "Abernathy", "Tsukuda",
        "Brannigan", "Delacroix", "Ekwueme", "Fairweather", "Gallo", "Haverford", "Ivanova", "Jansen", "Kowalczyk",
        "Lachance", "Marchetti", "Nakashima", "Oyelaran", "Prescott", "Quiroga", "Rasmussen", "Szabo", "Thorne",
        "Ueda", "Vasquez-Hale", "Whitlock", "Yilmaz", "Zelenko", "Achterberg", "Bellweather", "Coombs", "Drummond",
        "Esterhazy", "Fitzwilliam", "Grummond", "Halvorsen"]
# Name sets for held offices that must carry clients no earlier office had (gen --names N). Invented; none is a
# name of the owner's family.
NAMESETS = {
    1: (FIRST, LAST),
    2: (["Albrecht", "Brisa", "Caius", "Dagny", "Eamon", "Fiora", "Gideon", "Halcyon", "Ilse", "Jory", "Katriel",
         "Lysander", "Maelis", "Nerys", "Oswin", "Perpetua", "Ruadh", "Sabeen", "Tamsin", "Undine", "Valko", "Wilhelmina",
         "Xanthe", "Yorick", "Zinnia", "Alaric", "Bettany", "Cosimo", "Dorit", "Evander"],
        ["Quennell", "Ravensworth", "Sandoval-Pike", "Tregarthen", "Umberleigh", "Vanterpool", "Wetherell", "Yablonski",
         "Zabriskie", "Aldermaston", "Blackwood-Ince", "Corrigall", "Dunnachie", "Etheridge", "Farquharson", "Gorringe",
         "Hollingdrake", "Isherwood", "Jaramillo", "Kittredge", "Loughlin", "Mbeki-Ross", "Nethercott", "Ormerod",
         "Pendragon-Vale", "Quarmby", "Rowntree", "Strachwitz", "Tolliver", "Upjohn"]),
}


NAMESETS[3] = (["Anselm", "Briallen", "Corentin", "Elodie", "Emrik", "Fenella", "Gaspard", "Hesper", "Isidro",
                  "Jessamy", "Kester", "Liesl", "Marcellin", "Nerissa", "Orrin", "Pilar", "Quillon", "Rosamund", "Soren",
                  "Thea", "Ulric", "Verity", "Wystan", "Ximena", "Yannick", "Zelda", "Ambrose", "Bryony", "Cyprian",
                  "Damaris"],
                 ["Ashcombe", "Bellcastle", "Carraway", "Delacourt", "Eversleigh", "Fenwick-Lowe", "Glanville",
                  "Harrowgate", "Inchbald", "Jessop", "Kingsmill", "Lockwood-Ames", "Merriweather", "Nightingale-Roe",
                  "Oakshott", "Pemberley", "Quickenden", "Rathbone", "Stallworth", "Thistlewood", "Underhay",
                  "Valentine-Moss", "Whitcombe", "Yelverton", "Zouche", "Abernethy-Cole", "Brackenbury", "Cheverell",
                  "Dunstable", "Edgecombe"])
NAMESETS[4] = (["Aurelio", "Bronwen", "Clement", "Drusilla", "Elric", "Fausta", "Galen", "Honoria", "Ivo", "Jacinta",
                  "Kaspar", "Leocadia", "Marius", "Nadira", "Octavian", "Philippa", "Quintus", "Rhosyn", "Severin",
                  "Tabitha", "Urbano", "Viveka", "Waldo", "Xavia", "Yestin", "Zenobia", "Augustin", "Berenice",
                  "Cornelius", "Delphina"],
                 ["Arkwright", "Bramhall", "Coldicott", "Dewhurst", "Elphinstone", "Fothergill", "Gatehouse",
                  "Hazeldine", "Ingleby", "Jellicoe", "Kenward", "Larkspur-Hay", "Middlemiss", "Nettleford",
                  "Oxenbridge", "Prendergast", "Quayle-Dorr", "Ravenhill", "Sowerby", "Tremayne", "Uppington",
                  "Vosper", "Wainwright-Lyle", "Yardley", "Zeal-Martin", "Ashdown", "Birtwhistle", "Copplestone",
                  "Draycott", "Emmerson-Kyte"])


NAMESETS[5] = (["Abelard", "Brigida", "Casimir", "Dulcie", "Eustace", "Florentyna", "Gwilym", "Hortensia", "Ignatius",
                  "Juniper", "Konrad", "Lucasta", "Melisande", "Nestor", "Odalys", "Peregrine", "Quilla", "Radomir",
                  "Sidonie", "Thaddeus", "Ursula", "Vitus", "Winifred", "Xenia", "Ysolde", "Zebulon", "Aldous", "Barnaby",
                  "Celestine", "Dashiell"],
                 ["Allardyce", "Bellingham-Vere", "Cartwright-Noy", "Davenhill", "Eastlake", "Fairbairn", "Greyhurst",
                  "Holloway-Penn", "Illingworth", "Jessamine", "Kilbride", "Lathbury", "Montacute", "Northcote",
                  "Ottershaw", "Pickersgill", "Quorndon", "Rushworth", "Shillingford", "Thackeray-Lund", "Ulverston",
                  "Vavasour", "Westmacott", "Yeardley", "Zennor", "Ambleside", "Brockhurst", "Calverley", "Dimmock",
                  "Endicott-Ware"])


def use_names(k):
    """Draw households from name set k (1 = the pool every office up to pass 10 used)."""
    global FIRST, LAST
    FIRST, LAST = NAMESETS[k]


STREETS = ["Quarry Lantern Rd", "Bittern Cove Ln", "Old Mill Spur", "Heron Watch Ct", "Saltbox Way", "Cinder Hollow Dr",
           "Ferrymead Ave", "Larkspur Bend", "Tidewrack St", "Copper Kettle Rd", "Gullwing Pl", "Marsh Hen Ct"]
TOWNS = ["Severna Park, MD 21146", "Glen Burnie, MD 21061", "Annapolis, MD 21401", "Pasadena, MD 21122",
         "Towson, MD 21204", "Catonsville, MD 21228", "Arnold, MD 21012", "Millersville, MD 21108",
         "Dundalk, MD 21222", "Odenton, MD 21113"]

EMPLOYERS = ["Harborline Dental Group LLC", "Patapsco Valley Machining Inc", "Bayglass Logistics Co",
             "Severn Ridge Veterinary PC", "Magothy Marine Supply Inc", "Chesterwick Engineering LLC",
             "Linthicum Avionics Services", "Fernhill Elementary Charter", "Quayside Coffee Roasters LLC",
             "Brightwater Home Health Inc", "Gunpowder Falls Outfitters", "Riverbend Architectural Studio",
             "Old Bay Orthodontics PA", "Kestrel Point Software Inc", "Northpoint Community Pharmacy"]
BANKS = ["Severn Ridge Credit Union", "Chesapeake Lantern Bank", "Tidewater Federal Savings", "Arundel Mutual Bank",
         "Bayview Teachers FCU", "Patuxent Online Savings"]
BROKERS = ["Patapsco Brokerage Services", "Fells Point Investments LLC", "Keystone Harbor Securities",
           "Lighthouse Index Brokerage"]
LENDERS = ["Magothy Mortgage Co", "Shoreline Home Lending", "Annapolis Hearth Mortgage", "Bayline Home Loans Corp"]
PARTNERSHIPS = ["Cove Street Rentals LP", "Ironworks Lofts Partners LLC", "Millrace Dental Real Estate LP",
                "Harbor East Parking Associates", "Glenmore Self Storage Fund LP"]
CLIENTS_1099 = ["Wavecrest Marketing LLC", "Pinehaven Property Mgmt", "Ridgeline Event Rentals",
                "Blue Heron Publishing Co", "Saltmarsh Media Group", "Tern & Tide Catering LLC"]
LANDLORD_PAYERS = ["Cobblestone Property Mgmt", "Harbor Lights Realty Group", "Eastport Leasing Services"]
INSURERS = ["State Health Exchange (Demo)", "Bay State Marketplace (Demo)"]


def ssn(rng):
    return f"9{rng.randint(0, 99):02d}-00-{rng.randint(0, 9999):04d}"


def ein(rng):
    return f"00-{rng.randint(1000000, 9999999)}"


def address(rng):
    return f"{rng.randint(100, 9899)} {rng.choice(STREETS)}", rng.choice(TOWNS)


def masked(tin, style):
    last4 = tin[-4:]
    return {"stars": f"***-**-{last4}", "x": f"XXX-XX-{last4}", "full": tin}[style]


def household(rng, used_names):
    while True:
        first, last = rng.choice(FIRST), rng.choice(LAST)
        if (first, last) not in used_names and last not in {l for _, l in used_names}:
            break
    used_names.add((first, last))
    married = rng.random() < 0.55
    people = [{"first": first, "last": last, "ssn": ssn(rng)}]
    if married:
        while True:
            f2 = rng.choice(FIRST)
            if f2 != first:
                break
        people.append({"first": f2, "last": last, "ssn": ssn(rng)})
    a1, a2 = address(rng)
    return {"people": people, "addr1": a1, "addr2": a2}
