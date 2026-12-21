"""Pruebas del widget de noticias."""

from datetime import UTC, datetime, timedelta

import pytest
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QLineEdit,
    QPushButton,
)
from pytestqt.qtbot import QtBot

from atalaya.config import Prefs, Topic
from atalaya.services.news.models import NewsBatch, NewsItem
from atalaya.ui.components.chip import Chip
from atalaya.ui.components.clickable_card import CARD_PADDING
from atalaya.ui.theme.tokens import SPACE_XS, SPACING_SCALE, TOPIC_PALETTE
from atalaya.ui.widgets.news.featured_card import FeaturedCard
from atalaya.ui.widgets.news.news_card import CARD_OBJECT_NAME, NewsCard, format_relative_time
from atalaya.ui.widgets.news.news_widget import NewsWidget
from atalaya.ui.widgets.news.topics_dialog import TopicsDialog

TOPIC_IDS = ("actualidad", "tecnologia", "ciencia", "videojuegos")
LARGE_BATCH_SIZE = 30
RESIZE_START = 200
RESIZE_END = 700
RESIZE_STEP = 7
FILTER_INTERVAL_STEPS = 7
WIDGET_HEIGHT = 600


class _FakeAggregator:
    def __init__(self, batch: NewsBatch) -> None:
        self.batch = batch
        self.calls = 0

    def fetch_all(self, topics: list[object], max_age_days: int) -> NewsBatch:
        del topics, max_age_days
        self.calls += 1
        return self.batch


def _item(item_id: str, topic_id: str, minutes_ago: int = 5) -> NewsItem:
    return NewsItem(
        id=item_id,
        title=f"Noticia {item_id} con un título suficientemente largo para recortarlo",
        source="Fuente de prueba",
        url=f"https://example.com/{item_id}",
        published=datetime.now(UTC) - timedelta(minutes=minutes_ago),
        topic_id=topic_id,
    )


def _batch(item_count: int = 3) -> NewsBatch:
    items = [
        _item(f"noticia-{index}", TOPIC_IDS[index % len(TOPIC_IDS)], index)
        for index in range(item_count)
    ]
    return NewsBatch(
        items=items,
        errors={},
        fetched_at=datetime.now(UTC),
    )


def test_featured_card_keeps_stable_height_for_long_titles(qtbot: QtBot) -> None:
    """Mantiene la altura de la tarjeta con titulares cortos o muy largos."""
    card = FeaturedCard()
    qtbot.addWidget(card)
    short_item = _item("short", TOPIC_IDS[0]).model_copy(update={"title": "Titular corto"})
    long_item = _item("long", TOPIC_IDS[0]).model_copy(update={"title": "a" * 300})

    card.set_items([short_item], {})
    short_height = card.sizeHint().height()
    card.set_items([long_item], {})

    assert card.sizeHint().height() == short_height


def _topic() -> Topic:
    return Topic(
        id=TOPIC_IDS[0],
        name="Tema",
        query="tema",
        color=TOPIC_PALETTE[0],
        lang="es",
        enabled=True,
    )


def test_clickable_cards_share_padding_and_spacing_from_the_scale(qtbot: QtBot) -> None:
    """Las tarjetas pulsables de noticias toman padding y espaciado de la escala."""
    card = NewsCard(_item("a", TOPIC_IDS[0]), _topic(), datetime.now(UTC))
    featured = FeaturedCard()
    qtbot.addWidget(card)
    qtbot.addWidget(featured)

    assert card.layout().contentsMargins().left() == CARD_PADDING
    assert card.layout().spacing() == SPACE_XS
    assert featured.layout().spacing() == SPACE_XS


def test_news_card_spacing_values_are_on_the_scale(qtbot: QtBot) -> None:
    """Los márgenes 12/10 y el espaciado 4 que arrastraba la tarjeta, se van."""
    card = NewsCard(_item("a", TOPIC_IDS[0]), _topic(), datetime.now(UTC))
    qtbot.addWidget(card)
    margins = card.layout().contentsMargins()

    assert margins.left() in SPACING_SCALE
    assert margins.top() in SPACING_SCALE
    assert card.layout().spacing() in SPACING_SCALE


def test_news_card_exposes_the_four_states(qtbot: QtBot) -> None:
    """La tarjeta migrada ya no escribe sus estados a mano."""
    card = NewsCard(_item("a", TOPIC_IDS[0]), _topic(), datetime.now(UTC))
    qtbot.addWidget(card)
    sheet = card.styleSheet()

    for state in (":hover", ":focus", ":pressed"):
        assert f"QWidget#{CARD_OBJECT_NAME}{state}" in sheet


def test_featured_card_minimum_height_is_on_the_scale(qtbot: QtBot) -> None:
    """El mínimo de 180 px que estaba escrito a mano sale de la escala.

    Una altura de componente no tiene por qué ser un peldaño de la escala de
    espaciado, pero sí tiene que ser múltiplo de ``SPACE_XS``.
    """
    card = FeaturedCard()
    qtbot.addWidget(card)

    assert card.minimumHeight() % SPACE_XS == 0


def test_featured_card_chip_keeps_the_global_padding(qtbot: QtBot) -> None:
    """El chip con color ya no fuerza su propio padding 6/10."""
    card = FeaturedCard()
    qtbot.addWidget(card)
    card.set_items([_item("a", TOPIC_IDS[0])], {TOPIC_IDS[0]: _topic()})

    assert "padding" not in card._topic_chip.styleSheet()
    assert card._topic_chip.text() == "Tema"


@pytest.mark.parametrize(
    ("delta", "expected"),
    [
        (timedelta(seconds=30), "ahora"),
        (timedelta(minutes=5), "hace 5 min"),
        (timedelta(hours=3), "hace 3 h"),
        (timedelta(days=2), "hace 2 d"),
    ],
)
def test_format_relative_time(delta: timedelta, expected: str) -> None:
    """Formatea minutos, horas y días desde una fecha conocida."""
    now = datetime.now(UTC)

    assert format_relative_time(now - delta, now) == expected


def test_news_widget_renders_batch_and_filters_by_topic(qtbot: QtBot) -> None:
    """Construye el lote en un worker y reduce las cards al filtrar."""
    aggregator = _FakeAggregator(_batch())
    widget = NewsWidget(aggregator, Prefs(), lambda: None)
    qtbot.addWidget(widget)

    widget.refresh()

    qtbot.waitUntil(lambda: len(widget.findChildren(NewsCard)) == 3)
    assert aggregator.calls == 1
    ia_chip = next(
        chip for chip in widget.findChildren(Chip) if chip.property("filterId") == "tecnologia"
    )
    ia_chip.click()

    qtbot.waitUntil(lambda: len(widget.findChildren(NewsCard)) == 1)
    assert ia_chip.isChecked()
    assert {card._item.topic_id for card in widget.findChildren(NewsCard)} == {"tecnologia"}


def test_news_widget_resize_and_filter_does_not_overflow(qtbot: QtBot) -> None:
    """Redimensiona y filtra sin provocar recursión de pila."""
    aggregator = _FakeAggregator(_batch(LARGE_BATCH_SIZE))
    widget = NewsWidget(aggregator, Prefs(), lambda: None)
    qtbot.addWidget(widget)
    widget.resize(RESIZE_START, WIDGET_HEIGHT)
    widget.show()

    qtbot.waitUntil(lambda: len(widget.findChildren(NewsCard)) == LARGE_BATCH_SIZE)
    filter_chips = [
        chip for chip in widget.findChildren(Chip) if chip.property("filterId") is not None
    ]
    for step, width in enumerate(range(RESIZE_START, RESIZE_END + 1, RESIZE_STEP)):
        widget.resize(width, WIDGET_HEIGHT)
        QApplication.processEvents()
        if step > 0 and step % FILTER_INTERVAL_STEPS == 0:
            filter_chips[(step // FILTER_INTERVAL_STEPS) % len(filter_chips)].click()
            QApplication.processEvents()


def test_topics_dialog_returns_new_topic(qtbot: QtBot) -> None:
    """Añade un tema y devuelve la lista actualizada con un id único."""
    dialog = TopicsDialog(Prefs().news.topics)
    qtbot.addWidget(dialog)
    add_button = next(
        button for button in dialog.findChildren(QPushButton) if button.text() == "Añadir"
    )
    add_button.click()
    name_input, query_input = dialog.findChildren(QLineEdit)
    name_input.setText("Unicaja")
    query_input.setText('"Unicaja" basketball')

    button_box = dialog.findChild(QDialogButtonBox)
    assert button_box is not None
    save_button = button_box.button(QDialogButtonBox.StandardButton.Save)
    assert save_button is not None
    save_button.click()

    assert dialog.result() == QDialog.DialogCode.Accepted
    new_topic = dialog.topics()[-1]
    assert new_topic.id == "unicaja"
    assert new_topic.name == "Unicaja"
    assert new_topic.query == '"Unicaja" basketball'
    assert new_topic.enabled is True
