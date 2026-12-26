"""The short path for small models: only facts that pass every check reach the reader."""
import json
from types import SimpleNamespace

import pytest

from evaluation.checks import classify
from llm import ModelUnavailable
from rag import overview
from rag.compact import complete_items, quote_window
from rag.config import RAGConfig
from rag.engine import LiteraryAssistant
from rag.models import Passage

from test_engine import StubRetriever
from test_local_index import make_index

TRUE = {"source": "S1", "quote": "", "statement": "Josef K. a été arrêté un matin."}


class ScriptedModel:
    """Answers each call with the next scripted payload; an exception is raised."""

    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def chat(self, **kwargs):
        self.calls.append(kwargs)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return {"message": {"content": reply if isinstance(reply, str) else json.dumps(reply, ensure_ascii=False)}}


def compact(index, *replies):
    config = RAGConfig.from_env("small-model").for_model_size(4.7)
    return LiteraryAssistant(retriever=StubRetriever(index), config=config, llm_provider=ScriptedModel(*replies))


@pytest.fixture
def index(tmp_path):
    return make_index(tmp_path)


def quote_of(passage):
    return " ".join(passage.text.split()[:8])


def test_the_profile_follows_the_model_size_and_explicit_settings_win(monkeypatch):
    for name in ("RAG_PROFILE", "RAG_NUM_CTX", "RAG_LLM_RERANK"):
        monkeypatch.delenv(name, raising=False)
    base = RAGConfig.from_env()
    assert base.for_model_size(9.7) == base and base.for_model_size(None) == base
    small = base.for_model_size(4.7)
    assert small.compact and small.context_window == 4096 and small.num_gpu == 99 and not small.llm_rerank
    monkeypatch.setenv("RAG_NUM_CTX", "8192")
    assert RAGConfig.from_env().for_model_size(4.7).context_window == 8192
    monkeypatch.setenv("RAG_PROFILE", "standard")
    assert not RAGConfig.from_env().for_model_size(4.7).compact


def test_refused_and_unquoted_facts_are_removed_and_the_others_kept(index):
    passage = index.get_passage("trial_1")
    facts = [{**TRUE, "quote": quote_of(passage)},
             {"source": "S1", "quote": quote_of(passage), "statement": "Josef K. est juge."},
             {"source": "S1", "quote": "une phrase que le livre ne contient pas", "statement": "Josef K. est mort."}]
    assistant = compact(index, {"status": "answer", "facts": facts}, {"fact_1": True, "fact_2": False})
    answer = assistant.answer("Who arrested Josef?", work_ids=["trial"], top_k=1)
    assert classify(answer) == "answered"
    assert answer.text == f"{TRUE['statement']} [{answer.citations[0].chunk_id}]"
    assert len(assistant.llm.calls) == 2


def test_nothing_is_answered_when_every_fact_is_refused(index):
    quote = quote_of(index.get_passage("trial_1"))
    assistant = compact(index, {"status": "answer", "facts": [{**TRUE, "quote": quote}]}, {"fact_1": False})
    answer = assistant.answer("Who arrested Josef?", work_ids=["trial"], top_k=1)
    assert classify(answer) == "fallback" and TRUE["statement"] not in answer.text


def test_verified_quotes_are_shown_when_the_check_has_no_time_left(index):
    quote = quote_of(index.get_passage("trial_1"))
    assistant = compact(index, {"status": "answer", "facts": [{**TRUE, "quote": quote}]}, ModelUnavailable("trop long"))
    answer = assistant.answer("Who arrested Josef?", work_ids=["trial"], top_k=1)
    assert classify(answer) == "quoted"
    assert quote.strip('"“” ') in answer.text and TRUE["statement"] not in answer.text


def test_a_false_premise_without_facts_is_still_corrected(index):
    assistant = compact(index, {"status": "premise_false", "facts": []})
    answer = assistant.answer("Pourquoi Josef est-il marié ?", work_ids=["trial"], top_k=1)
    assert classify(answer) == "premise_rejected" and not answer.citations


def test_a_question_about_a_person_reads_their_first_appearance():
    passages = [Passage("w", "W", chapter, f"c{chapter}", text, chunk_index=0) for chapter, text in
                enumerate(["Rien ici.", "Un comptable nommé Danglars entra.", "Danglars parla.", "Danglars partit loin."], 1)]
    fake = SimpleNamespace(index=SimpleNamespace(passages=passages, works={"w": None}))
    found = LiteraryAssistant._with_first_mentions(fake, "Qui est Danglars ?", [passages[3]], ["w"], None)
    assert [p.chunk_id for p in found] == ["c2", "c3", "c4"]
    found = LiteraryAssistant._with_first_mentions(fake, "Qui est Danglars ?", [], ["w"], 2)
    assert [p.chunk_id for p in found] == ["c2"]


def test_the_beginning_of_a_book_is_its_first_chapters():
    passages = [Passage("w", "W", chapter, f"c{chapter}", "texte") for chapter in range(1, 118)]
    fake = SimpleNamespace(index=SimpleNamespace(passages=passages, works={"w": None}))
    limit = lambda question, reading: LiteraryAssistant._opening_limit(fake, question, ["w"], reading)
    assert limit("Qui est Dantès au début du livre ?", None) == 6
    assert limit("Qui est Dantès au début du livre ?", 2) == 2
    assert limit("Qui est Dantès ?", None) is None


def test_asking_who_someone_is_never_becomes_a_summary():
    assert overview.infer_mode("Qui est Edmond Dantès au début du livre ?", "Ask") == "Ask"
    assert overview.infer_mode("Que se passe-t-il au début du livre ?", "Ask") == "Summarize"


def test_the_check_reads_what_surrounds_the_quote():
    text = "avant " * 200 + "Danglars était le comptable du navire. " + "après " * 200
    window = quote_window("était le comptable du navire", text, 30)
    assert "Danglars était le comptable du navire" in window and len(window) < 120


def test_complete_facts_survive_a_cut_off_output():
    assert complete_items('{"status": "answer", "facts": [{"source": "S1"}, {"source": "S', "facts") == [{"source": "S1"}]


@pytest.mark.parametrize("source, relation, target, sentence, expected", [
    ("Noirtier", "père de", "Villefort", "Noirtier est le père de Villefort.", True),
    ("Morcerf", "ennemi de", "Danglars", "Morcerf ne veut pas épouser mademoiselle Danglars.", False),
    ("Valentine", "sœur de", "Noirtier", "Allez rejoindre votre sœur Valentine chez Noirtier.", False),
    ("Mercédès", "mère de", "Albert", "Albert, mon enfant, dit Mercédès, partons.", True),
])
def test_a_tie_needs_its_own_words_in_the_sentence(source, relation, target, sentence, expected):
    assert overview._states_tie(source, relation, target, sentence) is expected


def test_relations_for_a_small_model_quote_the_chosen_sentence(monkeypatch):
    text = "Un soir, Valentine parla à Morrel. On savait que Noirtier était le père de Villefort. Ils virent Noirtier, puis Villefort et Valentine."
    passages = [Passage("w", "W", chapter, f"c{chapter}", text, language="fr") for chapter in (1, 2, 3, 4)]
    model = ScriptedModel({"S1": ["Noirtier", "père de", "Villefort"], "S2": ["Morrel", "frère de", "Valentine"]}, {"fact_1": True})
    fake = SimpleNamespace(
        index=SimpleNamespace(passages=passages, works={"w": None}), llm=model, model="m",
        config=RAGConfig.from_env("m").for_model_size(4.0),
        _answer_language=LiteraryAssistant._answer_language, _quote_in_source=LiteraryAssistant._quote_in_source)
    monkeypatch.setattr(overview, "tie_sentences", lambda *args: [
        (passages[0], "On savait que Noirtier était le père de Villefort."), (passages[0], "Un soir, Valentine parla à Morrel.")])
    answer = overview.relationship_answer(fake, "Montre-moi les liens entre les personnages", ["w"], None)
    assert [(edge.label) for edge in answer.visualization.edges] == ["père de"]
    assert answer.raw["evidence_quotes"] == {"c1": "On savait que Noirtier était le père de Villefort."}


def test_relations_show_the_sentences_when_the_check_has_no_time_left(index, monkeypatch):
    sentence = "On savait que Noirtier était le père de Villefort."
    passage = Passage("trial", "The Trial", 1, "x1", sentence)
    index.passages.append(passage)
    monkeypatch.setattr(overview, "main_characters", lambda *args: ["Noirtier", "Villefort"])
    assistant = compact(index, {"S1": ["Noirtier", "père de", "Villefort"]}, ModelUnavailable("trop long"))
    answer = assistant.answer("Montre-moi les liens entre les personnages", work_ids=["trial"])
    assert classify(answer) == "quoted" and sentence in answer.text and [p.chunk_id for p in answer.citations] == ["x1"]
