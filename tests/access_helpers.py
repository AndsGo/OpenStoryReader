import base64
from playwright.sync_api import expect


def auth_headers(password):
    return {'Authorization': 'Basic ' + base64.b64encode(('family:' + password).encode()).decode()}


def setup_parent(page):
    # Local and portal pages open directly in parent mode without a PIN.
    expect(page.locator('#manageMenu')).to_be_visible()


def click_manage(page, selector):
    if not page.locator(selector).is_visible():
        page.click('#manageToggle')
    page.click(selector)


def click_book_menu(page, selector):
    if not page.locator(selector).is_visible():
        page.click('#bookMore')
    page.click(selector)


def wait_until(page, predicate):
    # Playwright wait_for_function uses eval, which is blocked by the reader CSP.
    from time import monotonic
    deadline = monotonic() + 8
    while not page.evaluate(predicate):
        if monotonic() >= deadline:
            raise AssertionError(predicate)
        page.wait_for_timeout(50)
