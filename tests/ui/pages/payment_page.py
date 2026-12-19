"""Page object for the payment form: tests talk to this, not to raw selectors."""
from playwright.sync_api import Page, expect


class PaymentPage:
    def __init__(self, page: Page):
        self.page = page
        self.from_input = page.locator("#from")
        self.to_input = page.locator("#to")
        self.amount_input = page.locator("#amount")
        self.method_select = page.locator("#method")
        self.pay_button = page.locator("#pay")
        self.result = page.get_by_role("status")

    def open(self):
        self.page.goto("/")
        expect(self.page.get_by_role("heading", name="Make a payment")).to_be_visible()
        return self

    def pay(self, to_account: str, amount_rupees: str, method: str = "EFT", from_account: str = "ACC-1001"):
        self.from_input.fill(from_account)
        self.to_input.fill(to_account)
        self.amount_input.fill(amount_rupees)
        self.method_select.select_option(method)
        self.pay_button.click()
        return self
