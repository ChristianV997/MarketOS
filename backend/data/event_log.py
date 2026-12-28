class EventLog:

    MAX_ROWS = 10_000

    def __init__(self):
        self.rows = []
        # Rows trimmed off the front: rows[i] is the (dropped + i)th row logged.
        self.dropped = 0

    def log_batch(self, results):
        self.rows.extend(results)
        if len(self.rows) > self.MAX_ROWS:
            self.dropped += len(self.rows) - self.MAX_ROWS
            self.rows = self.rows[-self.MAX_ROWS:]
