"""Load testing for Streamlit using Locust.

This file defines load testing scenarios for Streamlit applications.
Run with: locust -f e2e_locust/locustfile.py --host=http://localhost:8501

For more information: https://docs.locust.io/
"""

from locust import HttpUser, TaskSet, between, task


class StreamlitUser(HttpUser):
    """Simulates a user interacting with a Streamlit app."""

    wait_time = between(1, 5)  # Wait 1-5 seconds between tasks

    @task(3)
    def view_homepage(self):
        """View the homepage - most common action."""
        self.client.get("/")

    @task(2)
    def health_check(self):
        """Check the health endpoint."""
        with self.client.get("/_stcore/health", catch_response=True) as response:
            if response.status_code == 200 and response.text == "ok":
                response.success()
            else:
                response.failure(f"Health check failed: {response.text}")

    @task(1)
    def view_static_assets(self):
        """Load static assets."""
        self.client.get("/static/css/main.css", name="/static/[assets]")
        self.client.get("/static/js/main.js", name="/static/[assets]")

    @task(1)
    def websocket_simulation(self):
        """Simulate WebSocket connection for app updates.

        Note: Locust doesn't natively support WebSocket load testing well.
        For comprehensive WebSocket testing, consider using tools like:
        - Artillery
        - k6
        - Custom Python scripts with websockets library
        """
        # This is a placeholder - WebSocket testing requires different tools
        pass

    def on_start(self):
        """Called when a simulated user starts."""
        # Could perform login or session initialization here
        pass


class WebsiteLoadTest(TaskSet):
    """More complex load testing scenario with multiple user behaviors."""

    @task(5)
    def casual_user(self):
        """Simulates a casual user browsing the app."""
        self.client.get("/")
        self.wait()
        self.client.get("/_stcore/health")

    @task(2)
    def power_user(self):
        """Simulates a power user making multiple requests."""
        for i in range(5):
            self.client.get("/")
            self.wait()

    def wait(self):
        """Small wait between requests."""
        import time
        time.sleep(1)


class AdvancedStreamlitUser(HttpUser):
    """Advanced user with more complex behaviors."""

    tasks = [WebsiteLoadTest]
    wait_time = between(2, 8)
    host = "http://localhost:8501"


# Load testing configurations:
#
# Light load:
#   locust -f locustfile.py --users 10 --spawn-rate 1 --run-time 1m
#
# Medium load:
#   locust -f locustfile.py --users 100 --spawn-rate 10 --run-time 5m
#
# Heavy load:
#   locust -f locustfile.py --users 1000 --spawn-rate 100 --run-time 10m
#
# Stress test:
#   locust -f locustfile.py --users 5000 --spawn-rate 500 --run-time 30m
