from playwright.sync_api import expect


def setup_parent(page):
    # Access initialization reveals the button and may open setup in the same task.
    expect(page.locator('#unlock')).to_have_text('Set parent PIN')
    if not page.locator('#pinDialog').is_visible():
        page.click('#unlock')
    page.fill('#pin', '123456')
    page.fill('#again', '123456')
    with page.expect_navigation():
        page.click('#submitPin')
    expect(page.locator('#lock')).to_be_visible()


def wait_until(page, predicate):
    # Playwright wait_for_function uses eval, which is blocked by the reader CSP.
    from time import monotonic
    deadline = monotonic() + 8
    while not page.evaluate(predicate):
        if monotonic() >= deadline:
            raise AssertionError(predicate)
        page.wait_for_timeout(50)
