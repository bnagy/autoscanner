# Working notes for this repository

This file records how work is done here: the environment, the gates that every change passes,
the rules that govern data, the definitions and their sources, and the conventions for the
prose in project documents. It is written for whoever picks the repository up next, human or
agent, and it assumes no knowledge of any earlier discussion.

## Environment

All Python runs from the project virtualenv at `/Users/ben/venv/py314`. The interpreter on the
PATH is a conda base environment that lacks the scientific stack, so a bare `python` or
`python3` in a command, a script or a document is a bug. Install the package and its
development dependencies from that interpreter with
`python -m pip install -e ".[dev]"`.

Five gates must pass before anything is committed:

```
ruff check .
mypy
pydoclint src
lint-imports
pytest
```

Linting uses a broad rule set at a line length of 100, and static typing is
`mypy --strict`. `pydoclint` enforces the docstring rule below: it checks that every
documented argument exists in the signature, that no argument is left undocumented, and
that a function which returns a value has a `Returns` section. `lint-imports` checks the
contracts in `pyproject.toml`: the library never imports a spike, nothing imports the CLI,
the model, the character layer and the price table are leaves, the corpus readers do not
depend on the scanners, and the library is a layered DAG from the CLI down to the model. A
change that needs a new edge changes the contract, deliberately. Tests run against `src`
through `pythonpath = ["src"]` in the project configuration, so no installation step is
needed to run them.

Docstrings follow Google style, and every public function, method and class carries one: a
one-line summary in the imperative mood, then `Args`, `Returns` and `Raises` sections
documenting each parameter, what comes back, and each exception the function raises
deliberately. A public function that takes no arguments still documents its return, because
the shape of the returned value is the part a caller needs. Private helpers carry a
docstring where their purpose is not obvious from the name, and are exempt from the section
requirement.

## How changes are made

Every module begins with a design note in `docs/design/`, which states its purpose, interface,
invariants, algorithm, failure modes and test plan. The note is reviewed and approved before
implementation starts; code written ahead of an approved note is thrown away rather than
reconciled. Tests are written next and reviewed as a specification in their own right, and only
then the implementation. Milestones and their exit gates are defined in `docs/plan.md`, and a
milestone does not begin until the gate of the one before it has been signed off.

Decisions that shape the project are recorded as ADRs under `docs/decisions/`, one file per
decision, with the alternatives that were rejected and the reason. When a ruling changes, a new
ADR supersedes the old one; the originals are not rewritten.

Improvements that are worth doing but are not scheduled are recorded under `docs/ideas/`, one note
per idea, once there is a measurement behind them. A note there states the problem, the evidence and
its date, the options, what would settle the question and what done would look like. Taking one up
means moving it to a design note and an ADR and deleting the idea, so that the directory stays a list
of open observations rather than a second plan.

An experimental branch is cleaned before it is merged. The cleanup removes what was written twice,
and the duplication report is how the pass finds it:
`/Users/ben/venv/py314/bin/python -m pylint --disable=all --enable=duplicate-code --score=n src spike`
prints each block of similar lines and the places it repeats. The report is a step in the cleanup
rather than a gate, because two functions can be parallel without being one function; each block is
either shared or left with the reason it stands.

Agents never merge a pull request, enable auto-merge for one, or push directly to `main`. Merging a
branch back into `main`, whether through a pull request or by direct push, is the project lead's
alone; an agent may open or update a pull request and leaves it unmerged for the project lead.

Contact with the maintainers and data providers is the project lead's to raise. Do not propose
reaching out to them, and do not draft correspondence to them.

## Architecture: language and meter

General Latin linguistic knowledge and its processing form one layer: the divisions, vowel lengths,
position rules, phonotactics and the tables that state them are the same for every meter. The meter
is the other layer: its template, its licences and its prices may differ. A change that makes one
meter read the language differently belongs in the meter layer and states why; it is never a new
general rule. `spike/reader.py` holds the language layer, `spike/scanner.py` composes its options
with the template, and the drivers choose the meter and write the record.

## Definitions and sources

The rule for project documents — that every claim a reader might want to check names its
source — holds for code, comments, docstrings and test names as well, and it holds first
for the terms the tool is built out of. Metrical and phonological vocabulary has more than
one formulation in the literature, and the general version is often not the one this tool
implements. The definition in force is the one the repository states, read from the file that
states it rather than recalled. Position is the case to check hardest, because the usual
phrasing of it is easy to get wrong: a syllable is heavy by position when its coda and the
onset of the syllable after it amount to two consonants between them, so a word-final
consonant standing before a vowel closes nothing, and a final `-m` is a case of its own. That
formulation belongs to `knowledge/quantity/position.toml`, which cites Allen pp. 64–65 and
p. 89 for it; `autoscanner.quantity.weight_options` implements it;
`docs/design/m1-orthography-syllabification.md`, under "What length by position actually
requires", argues it; and `docs/design/m2-quantity.md` §9 tests it. A docstring that restates
a rule is a claim about the language, and it is read against those before it is written.

A claim about the language needs a source the project already holds: a page of Allen, a
section of Allen and Greenough, a dictionary entry, or a design note with its citation. Where
no such source exists, the claim is either a measurement of the corpus, reported with the
command that produced it and the date it was taken, or it is not written. "The standard
rule" names no source and cannot stand in for one, and a citation that has not been opened is
worse than none, because the next reader takes it as evidence.

Compression is where these errors enter. A sentence that shortens "a coda and an onset amount
to two consonants between them" to "a closed syllable is heavy" states a different rule, and
a bullet in a design note or a line in a docstring is read with the same trust as the
paragraph it summarises. Where a statement in code, a comment, a docstring or a test disagrees
with the knowledge base, the knowledge base governs and the code is what changes.

## Data

No corpus material is committed to this repository. The input corpora, their provenance,
checksums, inventory and licence status are described in `docs/data.md`; local copies live
under `datasets/`, which is gitignored. Nothing derived from the pedecerto scansions may be
published, because their licence forbids derivative works; artefacts derived from the
hypotactic corpus carry CC-BY-SA-4.0. Any published artefact states which corpus it came from.

The review marks in `artefacts/gap-marks.json` are the reviewer's alone. They are made in the gap
review page and never by an agent, a script or a test fixture: code may read the marks and add a
new verdict, but a line is marked only after a person has reviewed it.

## Writing in project documents

Documents in this repository are read by people who were not present when the work was
discussed, often months later, and they have to stand on their own. That means complete
sentences, connected paragraphs, and an argument that a reader can follow from beginning to
end without the surrounding conversation. Where a list genuinely helps — options under
consideration, gates, an inventory of files — use one; where the content is a chain of
reasoning, write prose.

The failure to avoid is the compressed register of meeting notes: short clauses strung together
with commas, semicolons and dashes, each one a fragment, none of them carrying the connection
to the next. That style is quick to produce and slow to read, because it leaves the reader to
reconstruct the reasoning that connects one fragment to another. Prefer fewer sentences with
clearer joints, and let each one finish its thought.

Four further rules, all of which have been broken in this repository's short history:

1. Do not address the reader as "you", and do not refer to a conversation, an instruction, an
   email or a private assurance. A document records decisions and the reasons for them, not the
   exchanges that produced them. Where authority matters, name the role rather than the person.
2. Do not narrate the history of the document itself, such as what an earlier draft said or how
   a mistake came to be corrected. State the fact that is now true and let the commit message
   carry the history.
3. A chat reply is a different register from a document and may be terse. Brevity in
   conversation is not a precedent for the files.
4. Spell the phenomenon *diaeresis*. The corpus writes `dihaeresis`, and that spelling appears
   only where the source token itself is quoted — in `raw_features`, in a fixture, or in the
   sentence that names it. Prose, identifiers and headings use the standard spelling.

Every claim that a reader might want to check should name its source: a file path, a URL, a
publication, or a measurement together with the date it was taken.

## Replying in conversation

A reply in conversation is prose. It states its answer in the first sentence, adds the one qualifier
that changes the answer, and stops. Headings, bold run-in labels and one paragraph per point turn an
answer into a document nobody asked for, and they make the reader assemble the argument out of
labelled pieces; that is the failure described above, one register down. Two connected paragraphs of
complete sentences read faster than six headed blocks that each carry a single clause, even when the
paragraphs hold more words.

Four habits to leave out of a reply: a heading before each point; a list whose items are a chain of
reasoning rather than parallel facts; a closing summary that repeats what was just said; and a
sentence that announces what is about to be done instead of doing it. A table earns its place only
where the answer is numbers to compare.

The multiple-selection question tool (`ask_question`) must not be used, because its widget traps
clicks and interrupts replies. When an instruction is ambiguous, ask the clarifying question in
ordinary prose and wait for the answer.

## Conventions

- The study of verse rhythm, and every pattern belonging to it, is spelled **meter** and never
  "metre", in code, docstrings, tests and prose alike. Source field names that use the other
  spelling are quoted verbatim where they must be read, and normalised on ingestion.
- A **vowel** is long or short; a **syllable** is heavy or light. A macron marks a vowel whose
  length is known to be long, never a syllable that is heavy only by position, and never a vowel
  whose length is unknown. The corpus's own macra record syllable weight and are not evidence of
  vowel length.
- Commit messages are a single line, twenty-five words at most.
- `questions.md` is a working worksheet rather than a document. It is scheduled for deletion
  once its content has been settled into `docs/plan.md` and the ADRs.
