"""Advance the existing SQLite render queue without native Python threads.

The web worker is single-threaded. Each jobs poll advances a few sentences,
leaving cancellation and UI requests a chance to run between chunks.
"""

from listening.store import Store


class BrowserStore(Store):
    def __init__(self, root):
        super().__init__(root, background=False)
        self.active = None

    def jobs(self):
        if self.active is None:
            row = self._claim_job()
            if row is None:
                return super().jobs()
            self.active = self._process(row)
        for _ in range(3):
            try:
                next(self.active)
            except StopIteration:
                self.active = None
                break
        return super().jobs()

    def close(self):
        if self.active is not None:
            self.active.close()
        super().close()


def make_store(root):
    return BrowserStore(root)
