from locust import HttpUser, between, task


class CafeKhojVisitor(HttpUser):
    wait_time = between(1, 3)

    @task(3)
    def browse_cafes(self):
        self.client.get('/api/v1/cafes/')

    @task(2)
    def search_cafes(self):
        self.client.get('/api/v1/cafes/?search=Birtamode')

    @task(1)
    def view_locations_and_plans(self):
        self.client.get('/api/v1/locations/')
        self.client.get('/api/v1/subscription-plans/')
