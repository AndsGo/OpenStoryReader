from playwright.sync_api import expect


def setup_parent(page):
    # Local and portal pages open directly in parent mode without a PIN.
    expect(page.locator('#permissions')).to_be_visible()


def wait_until(page, predicate):
    # Playwright wait_for_function uses eval, which is blocked by the reader CSP.
    from time import monotonic
    deadline = monotonic() + 8
    while not page.evaluate(predicate):
        if monotonic() >= deadline:
            raise AssertionError(predicate)
        page.wait_for_timeout(50)
