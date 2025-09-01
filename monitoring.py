class Monitor:
    def log_sync_metric(self, **kwargs):
        print(f"[MONITOR] Sync metric: {kwargs}")

    def check_data_consistency(self, **kwargs):
        print(f"[MONITOR] Data consistency check: {kwargs}")

    def log_sync_summary(self, **kwargs):
        print(f"[MONITOR] Sync summary: {kwargs}")

    def log_alert(self, **kwargs):
        print(f"[MONITOR ALERT] {kwargs}")


monitor = Monitor()
