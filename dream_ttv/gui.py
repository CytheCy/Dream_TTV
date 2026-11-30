"""Native Qt Widgets interface, following the desktop's palette and fonts."""

import os
from pathlib import Path
from threading import Event

from PySide6.QtCore import QSettings, QThread, QTimer, QUrl, Signal, Qt
from PySide6.QtGui import QAction, QDesktopServices, QFont, QKeySequence
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog,
    QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QSpinBox, QSplitter,
    QTabWidget, QTextBrowser, QVBoxLayout, QWidget)

from .direction import DEFAULT_STYLE
from .provider import Connection
from .storyboard import Cancelled, Options, generate
from .text import parse_document


class Worker(QThread):
    progress = Signal(str, int, int)
    completed = Signal(str)
    failed = Signal(str)
    stopped = Signal(str)

    def __init__(self, source, output, connection, options, resume):
        super().__init__()
        self.arguments = source, output, connection, options
        self.resume = resume
        self.cancel = Event()

    def run(self):
        try:
            generate(*self.arguments, progress=self.progress.emit,
                     cancel=self.cancel, resume=self.resume)
            self.completed.emit(str(self.arguments[1]))
        except Cancelled as exc:
            self.stopped.emit(str(exc))
        except Exception as exc:
            self.failed.emit(str(exc))


class Window(QMainWindow):
    def __init__(self, initial_file: Path | None = None):
        super().__init__()
        self.setWindowTitle("Dream TTV — Prose to illustration prompts")
        self.resize(1260, 900)
        self.settings = QSettings("DreamTTV", "DreamTTV")
        self.worker = None
        self.result_path = None
        self.source_path = None
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        title = QLabel("Prose → illustration storyboard")
        font = QFont(title.font())
        font.setPointSize(font.pointSize() + 7)
        font.setBold(True)
        title.setFont(font)
        layout.addWidget(title)
        description = QLabel("One detailed prompt per sentence · Full-document context · A consistent visual world · No text in images")
        description.setWordWrap(True)
        layout.addWidget(description)

        self.connection_box = QGroupBox("AI connection")
        form = QFormLayout(self.connection_box)
        self.provider = QComboBox()
        for label, key in [("OpenAI", "openai"), ("Local Ollama", "ollama"), ("OpenAI-compatible service", "compatible")]:
            self.provider.addItem(label, key)
        self.model = QLineEdit()
        self.endpoint = QLineEdit()
        self.key = QLineEdit(os.environ.get("OPENAI_API_KEY", ""))
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText("Session only; never saved to settings or output")
        form.addRow("&Provider", self.provider)
        form.addRow("&Model", self.model)
        form.addRow("&Base URL", self.endpoint)
        form.addRow("API &key", self.key)
        self.disclosure = QLabel()
        self.disclosure.setWordWrap(True)
        form.addRow(self.disclosure)
        layout.addWidget(self.connection_box)
        self.provider.currentIndexChanged.connect(self.provider_changed)
        self.provider.setCurrentIndex(max(0, self.provider.findData(self.settings.value("provider", "openai"))))
        self.provider_changed()

        split = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(split, 1)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 4, 0)
        bar = QHBoxLayout()
        bar.addWidget(QLabel("Source prose"))
        bar.addStretch()
        self.open_button = QPushButton("Open text…")
        self.open_button.clicked.connect(self.open_file)
        bar.addWidget(self.open_button)
        left_layout.addLayout(bar)
        self.source = QPlainTextEdit()
        self.source.setPlaceholderText("Paste prose here, or open a UTF-8 .txt or .md file.\n\nMarkdown section headings guide context; they do not become image prompts.")
        left_layout.addWidget(self.source, 1)
        self.count = QLabel("0 sentences")
        left_layout.addWidget(self.count)
        split.addWidget(left)
        self.tabs = QTabWidget()
        self.sentences = QPlainTextEdit()
        self.sentences.setReadOnly(True)
        self.preview = QTextBrowser()
        self.preview.setOpenLinks(False)
        self.preview.setPlaceholderText("Your production bible and prompts will appear here.")
        self.raw = QPlainTextEdit()
        self.raw.setReadOnly(True)
        self.tabs.addTab(self.sentences, "Sentence map")
        self.tabs.addTab(self.preview, "Markdown review")
        self.tabs.addTab(self.raw, "Raw Markdown")
        split.addWidget(self.tabs)
        split.setSizes([570, 670])
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.setInterval(250)
        timer.timeout.connect(self.refresh_sentences)
        self.source.textChanged.connect(lambda: timer.start())

        self.direction_box = QGroupBox("Illustration direction")
        direction_layout = QVBoxLayout(self.direction_box)
        self.style = QPlainTextEdit(self.settings.value("style", DEFAULT_STYLE))
        self.style.setMaximumHeight(90)
        self.style.setAccessibleName("Art direction")
        direction_layout.addWidget(self.style)
        direction_layout.addWidget(QLabel("Every prompt requires faceless, transparent outline people and no text. Scene explanations and animation cues stay outside the image prompt."))
        layout.addWidget(self.direction_box)

        out = QHBoxLayout()
        out.addWidget(QLabel("Markdown file"))
        self.output = QLineEdit(str(Path.home() / "Documents" / "storyboard.prompts.md"))
        self.output.setAccessibleName("Output Markdown path")
        out.addWidget(self.output, 1)
        self.browse = QPushButton("Choose…")
        self.browse.clicked.connect(self.choose_output)
        out.addWidget(self.browse)
        layout.addLayout(out)
        controls = QHBoxLayout()
        self.resume = QCheckBox("Resume matching saved progress")
        self.resume.setChecked(True)
        controls.addWidget(self.resume)
        controls.addWidget(QLabel("Sentences per batch"))
        self.batch = QSpinBox()
        self.batch.setRange(1, 8)
        self.batch.setValue(4)
        controls.addWidget(self.batch)
        controls.addStretch()
        self.open_result = QPushButton("Open Markdown")
        self.open_result.setEnabled(False)
        self.open_result.clicked.connect(self.show_result)
        controls.addWidget(self.open_result)
        self.stop = QPushButton("Stop")
        self.stop.setEnabled(False)
        self.stop.clicked.connect(self.cancel_run)
        controls.addWidget(self.stop)
        self.start = QPushButton("Generate prompts")
        self.start.setDefault(True)
        self.start.clicked.connect(self.generate)
        controls.addWidget(self.start)
        layout.addLayout(controls)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        layout.addWidget(self.progress)
        self.statusBar().showMessage("Ready. Open prose and check the sentence map before generating.")
        action = QAction("Open prose…", self)
        action.setShortcut(QKeySequence.StandardKey.Open)
        action.triggered.connect(self.open_file)
        self.addAction(action)
        if initial_file:
            self.load_file(initial_file)

    def provider_changed(self):
        provider = self.provider.currentData()
        default_model = "gpt-5.1" if provider == "openai" else ""
        default_url = "http://localhost:11434" if provider == "ollama" else "https://api.openai.com/v1"
        self.model.setText(self.settings.value(f"{provider}/model", default_model))
        self.model.setPlaceholderText("Exact name of an installed model" if provider == "ollama" else "Model with JSON schema support")
        self.endpoint.setText(self.settings.value(f"{provider}/endpoint", default_url))
        self.key.setEnabled(provider != "ollama")
        self.disclosure.setText("Prose stays on your computer when this URL points to a locally running model." if provider == "ollama" else
                                "Generating sends the entire prose to this service for analysis and each prompt batch. API usage may be billed by the provider.")

    def refresh_sentences(self):
        source = self.source.toPlainText()
        items = parse_document(source)
        self.count.setText(f"{len(items)} sentences · {len(source):,} characters · Section headings excluded")
        self.sentences.setPlainText("\n\n".join(f"{s.id:03d} · {s.section}\n{s.text}" for s in items))

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open prose", str(self.source_path or Path.home()), "Prose (*.txt *.md);;All files (*)")
        if path:
            if self.source.document().isModified() and self.source.toPlainText().strip():
                if QMessageBox.question(self, "Replace source?", "Replace the edited prose in the editor?") != QMessageBox.StandardButton.Yes:
                    return
            self.load_file(Path(path))

    def load_file(self, path):
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as exc:
            QMessageBox.warning(self, "Could not open file", str(exc))
            return
        self.source_path = path.resolve()
        self.source.setPlainText(text)
        self.source.document().setModified(False)
        self.output.setText(str(self.source_path.with_suffix(".prompts.md")))
        self.refresh_sentences()

    def choose_output(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save prompts to Markdown", self.output.text(), "Markdown (*.md)")
        if path:
            self.output.setText(path if path.lower().endswith(".md") else path + ".md")

    def set_busy(self, busy):
        for widget in (self.start, self.open_button, self.source, self.connection_box,
                       self.direction_box, self.output, self.browse, self.resume, self.batch):
            widget.setEnabled(not busy)
        self.stop.setEnabled(busy)

    def generate(self):
        source = self.source.toPlainText()
        if not parse_document(source):
            QMessageBox.information(self, "No prose", "Open a text file or paste prose first.")
            return
        if not self.output.text().strip():
            QMessageBox.warning(self, "Choose output", "Choose a Markdown filename.")
            return
        output = Path(self.output.text()).expanduser().resolve()
        if output == self.source_path:
            QMessageBox.warning(self, "Choose another file", "The output must be different from your source file.")
            return
        if output.suffix.lower() != ".md":
            QMessageBox.warning(self, "Choose Markdown", "The output filename must end in .md.")
            return
        provider = self.provider.currentData()
        connection = Connection(provider, self.model.text().strip(), self.endpoint.text().strip(),
                                "" if provider == "ollama" else self.key.text().strip())
        try:
            connection.validate()
        except Exception as exc:
            QMessageBox.warning(self, "Check connection", str(exc))
            return
        if output.exists() and QMessageBox.question(self, "Replace Markdown?", f"Replace {output.name} when generation completes?") != QMessageBox.StandardButton.Yes:
            return
        self.settings.setValue("provider", provider)
        self.settings.setValue(f"{provider}/model", connection.model)
        self.settings.setValue(f"{provider}/endpoint", connection.endpoint)
        self.settings.setValue("style", self.style.toPlainText())
        self.result_path = output
        self.open_result.setEnabled(False)
        self.set_busy(True)
        self.progress.setValue(0)
        self.worker = Worker(source, output, connection, Options(self.style.toPlainText(), self.batch.value()), self.resume.isChecked())
        self.worker.progress.connect(self.update_progress)
        self.worker.completed.connect(self.completed)
        self.worker.failed.connect(self.failed)
        self.worker.stopped.connect(self.stopped)
        self.worker.finished.connect(self.worker_finished)
        self.worker.start()

    def update_progress(self, message, done, total):
        self.statusBar().showMessage(message)
        self.progress.setRange(0, total)
        self.progress.setValue(done)
        self.load_preview(partial=True)

    def load_preview(self, partial=False):
        if not self.result_path:
            return
        path = self.result_path.with_suffix(".partial.md") if partial else self.result_path
        if path.exists():
            try:
                value = path.read_text(encoding="utf-8")
                self.preview.setMarkdown(value)
                self.raw.setPlainText(value)
            except OSError:
                pass

    def completed(self, path):
        self.result_path = Path(path)
        self.load_preview()
        self.tabs.setCurrentWidget(self.preview)
        self.open_result.setEnabled(True)
        self.statusBar().showMessage(f"Complete — {path}")

    def failed(self, message):
        self.statusBar().showMessage("Generation failed. Completed batches remain saved.")
        QMessageBox.warning(self, "Could not finish generation", message)

    def stopped(self, message):
        self.statusBar().showMessage(message)

    def worker_finished(self):
        self.set_busy(False)
        self.worker.deleteLater()
        self.worker = None

    def cancel_run(self):
        if self.worker:
            self.worker.cancel.set()
            self.stop.setEnabled(False)
            self.statusBar().showMessage("Stopping after the current request returns (up to 180 seconds)…")

    def show_result(self):
        if self.result_path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.result_path)))

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            self.cancel_run()
            event.ignore()
            return
        event.accept()


def launch(path=None):
    app = QApplication.instance() or QApplication([])
    app.setApplicationName("Dream TTV")
    app.setDesktopFileName("io.dreamttv.DreamTTV")
    window = Window(path)
    window.show()
    return app.exec()
