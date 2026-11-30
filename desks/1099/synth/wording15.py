"""Pass 15 held wording (thirteenth set), built by a tenth method: CLOZE / FILLED SENTENCES.

No earlier set did this. Each W-9 field is a complete declarative sentence that ends where the
value is to be written ('The person or firm we remit to is called:'). It is not an imperative
instruction (that was pass 12) and not a numbered question under a section (that was pass 13).
Sentences are composed per page from a subject, a verb phrase and a complement, with an optional
lead-in ('On this file,', 'For remittance,'). Tax-status options are predicate complements
('a single person with no company'). Paired with existing layouts only (no new renderer):
'letter' on three pages in four, the rest the old 'stacked' layout. Written after the
structure/cert reader froze (21:11:13 EST 24 Nov 2026), never run through the reader or the
label model, and not compared with the reader's vocabulary. Name set 16 only. Not Boyd-signed.
"""

LEADS = ["", "On this file, ", "For remittance, ", "In the payee record, "]

SUBJECTS = {
    "name": ["the person or firm we remit to", "the party recorded for these payments",
             "the vendor this packet concerns"],
    "business": ["any other style this payee trades under", "a trading style, if there is one",
                 "a storefront wording different from the legal one"],
    "classification": ["the way this payee is organised for tax purposes",
                       "this payee's organisation, for reporting",
                       "the kind of taxpayer this payee is"],
    "llc_code": ["the tax letter for a limited-liability company",
                 "the letter that says how an LLC is taxed"],
    "exempt_code": ["any exemption code that applies", "an exemption mention, if there is one"],
    "address": ["the street where notices should be sent", "the number and street for correspondence"],
    "citystatezip": ["the town, state and postal code for those notices",
                     "the locality and postal code that complete the street"],
    "ssn": ["the nine-digit personal identifier, if this is a person",
            "the personal reference number, when one applies"],
    "ein": ["the nine-digit employer identifier, if this is a firm",
            "the employer reference number, when one applies"],
    "tin": ["the nine-digit fiscal identifier on file", "the reporting identifier for this payee"],
}

VERBS = {
    "name": ["is called", "is recorded as", "goes by this legal wording"],
    "business": ["is", "would be written", "is entered as"],
    "classification": ["is", "is treated as", "should be taken as"],
    "llc_code": ["is", "is entered as", "reads"],
    "exempt_code": ["is", "is shown as", "reads"],
    "address": ["is", "reads", "is written"],
    "citystatezip": ["are", "read", "are written"],
    "ssn": ["is", "reads", "is entered as"],
    "ein": ["is", "reads", "is entered as"],
    "tin": ["is", "reads", "is entered as"],
}

OPTIONS = {
    "individual": ["a single person with no company", "one person acting in their own name"],
    "c_corp": ["a corporation taxed under subchapter C", "a C-chapter corporation"],
    "s_corp": ["a corporation that has an S election", "an S-chapter corporation"],
    "partnership": ["a partnership of two or more persons", "a firm filed as a partnership"],
    "trust": ["a trust or an estate", "an estate or a trust"],
    "llc": ["a limited-liability company (letter follows)", "an LLC, with its tax letter below"],
}

TITLES = ["Payee record (substitute W-9): complete each sentence",
          "Remittance file — filled-sentence substitute W-9",
          "Vendor packet: finish the sentences below"]


def _sentence(rng, key):
    lead = rng.choice(LEADS)
    subj = rng.choice(SUBJECTS[key])
    verb = rng.choice(VERBS[key])
    body = f"{subj} {verb}"
    if lead:
        return f"{lead}{body}:"
    return body[0].upper() + body[1:] + ":"


def pool(rng):
    out = {k: [_sentence(rng, k)] for k in SUBJECTS}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["letter"] if rng.random() < 0.75 else ["stacked"]
    return out


def all_phrases():
    # representative stems, not every composition
    stems = [f"{s} {v}" for k in SUBJECTS for s in SUBJECTS[k] for v in VERBS[k]]
    opts = [o for v in OPTIONS.values() for o in v]
    return stems + opts + TITLES
