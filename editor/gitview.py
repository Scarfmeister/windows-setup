from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QLabel, QLineEdit, QListWidget, QListWidgetItem, QSplitter

from .views import show_example, layout, combo, button, viewer, confirm
from .repository import Repository
from .publication import public_path, guard_public


class GitView(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        box = layout()
        self.setLayout(box)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        box.addWidget(self.summary)
        bar = layout(True)
        self.remote = combo([])
        self.branch = QLineEdit()
        self.branch.setAccessibleName("Destination branch")
        show_example(self.branch, "git.branch")
        self.branch.setPlaceholderText("Branch · " + self.branch.placeholderText())
        self.refresh_button = button("Refresh", self.refresh)
        self.push_button = button("Review outgoing…", self.outgoing)
        for w in (self.refresh_button, self.remote, self.branch, self.push_button):
            bar.addWidget(w)
        box.addLayout(bar)
        self.destination = QLabel()
        self.destination.setWordWrap(True)
        box.addWidget(self.destination)
        split = QSplitter()
        self.files = QListWidget()
        self.diff = viewer()
        split.addWidget(self.files)
        split.addWidget(self.diff)
        split.setSizes([280, 620])
        box.addWidget(split, 1)
        bar = layout(True)
        self.message = QLineEdit()
        self.message.setAccessibleName("Commit message")
        show_example(self.message, "git.message")
        self.message.setPlaceholderText("Commit message · " + self.message.placeholderText())
        self.commit_button = button("Review commit…", self.commit)
        bar.addWidget(self.message)
        bar.addWidget(self.commit_button)
        box.addLayout(bar)
        self.files.currentItemChanged.connect(self.inspect)
        self.remote.currentTextChanged.connect(self.show_remote)

    def refresh(self):
        self.files.clear()
        self.diff.clear()
        self.remote.clear()
        self.destination.clear()
        self.commit_button.setEnabled(False)
        self.push_button.setEnabled(False)
        try:
            repo = self.repo = Repository(self.window.root)
            status = repo.status()
            branch = repo.branch()
            self.branch.setText(branch)
            try:
                ahead = repo.run("rev-list", "--count", "@{upstream}..HEAD").strip() + " ahead of cached upstream"
            except ValueError:
                count = repo.run("rev-list", "--count", "HEAD", "--not", "--remotes").strip()
                ahead = f"{count} local only · no tracked upstream"
            self.summary.setText(f"{branch or 'Detached HEAD'}   •   {len(status)} changes   •   "
                                 "Index / worktree status. Check approved public files only.")
            self.remote.addItems(repo.remotes())
            if not self.remote.count():
                self.destination.setText("No remote configured. Local commits are available.")
            self.commit_button.setEnabled(bool(branch))
            for path, code in status.items():
                if path.casefold().startswith("local/"):
                    continue
                item = QListWidgetItem(f"{code}   {path}")
                item.setToolTip(path)
                try:
                    public_path(self.window.root, path)
                    item.setData(Qt.UserRole, path)
                    item.setCheckState(Qt.Unchecked)
                except ValueError:
                    item.setFlags(Qt.NoItemFlags)
                self.files.addItem(item)
            self.window.git_label.setText(f"{branch or 'Detached'}  ·  {len(status)} awaiting commit\n{ahead}")
        except (ValueError, OSError) as error:
            self.summary.setText(str(error))
            self.window.git_label.setText("Local files only")

    def show_remote(self, remote):
        if remote:
            try:
                self.destination.setText(self.repo.destination(remote))
                self.push_button.setEnabled(True)
            except ValueError as error:
                self.destination.setText(str(error))
                self.push_button.setEnabled(False)

    def inspect(self, item):
        if item and item.data(Qt.UserRole):
            self.diff.setPlainText("Checking saved file…")
            path = item.data(Qt.UserRole)
            self.window.run(lambda: self.repo.review([path]),
                            lambda review: self.diff.setPlainText(review.diff))

    def commit(self):
        paths = [self.files.item(i).data(Qt.UserRole) for i in range(self.files.count())
                 if self.files.item(i).checkState() == Qt.Checked]
        msg = self.message.text().strip()
        try:
            guard_public(self.window.root, msg, self.window.ws.private.values())
        except ValueError as error:
            return self.window.error(error)
        if not msg:
            return self.window.error("Enter a commit message.")
        def reviewed(review):
            if confirm(self, "Review saved changes", msg + "\n\n" + review.diff, "Commit locally"):
                self.window.run(lambda: self.repo.commit(review, msg), self.committed)
        self.window.run(lambda: self.repo.review(paths), reviewed)

    def committed(self, _):
        self.message.clear()
        self.refresh()
        self.diff.setPlainText("Committed locally. Use Review outgoing to publish.")

    def outgoing(self):
        remote, branch = self.remote.currentText(), self.branch.text().strip()
        def reviewed(out):
            detail = f"{out.remote}   {out.destination}\nBranch   {out.branch}\n\n{out.history}"
            if confirm(self, "Confirm outgoing commits", detail, "Push listed commits"):
                self.window.run(lambda: self.repo.push(out), self.pushed)
        self.window.run(lambda: self.repo.outgoing(remote, branch), reviewed)

    def pushed(self, _):
        self.refresh()
        self.diff.setPlainText("Push succeeded.")
