"""Bounded MutationObserver for detecting dynamic form changes safely (Stage 32)."""

from __future__ import annotations

import logging
from typing import Any

from playwright.async_api import Page

logger = logging.getLogger("autonom.recruitment.applications.form_intelligence.dynamic.mutations")


SETUP_BOUNDED_MUTATION_OBSERVER_JS = """
() => {
    if (window.__autonomMutationLog) return;
    window.__autonomMutationLog = [];
    const maxEvents = 50;
    const obs = new MutationObserver((mutations) => {
        for (const m of mutations) {
            if (window.__autonomMutationLog.length >= maxEvents) break;
            if (m.type === 'childList' && (m.addedNodes.length || m.removedNodes.length)) {
                window.__autonomMutationLog.push({
                    type: 'dom_structure_change',
                    added: m.addedNodes.length,
                    removed: m.removedNodes.length,
                    target: m.target && m.target.tagName ? m.target.tagName.toLowerCase() : 'node',
                });
            } else if (m.type === 'attributes' && ['disabled', 'required', 'aria-required', 'aria-expanded', 'hidden', 'class'].includes(m.attributeName)) {
                window.__autonomMutationLog.push({
                    type: 'attribute_change',
                    attribute: m.attributeName,
                    target_id: m.target && m.target.id ? m.target.id : null,
                });
            }
        }
    });
    if (document.body) {
        obs.observe(document.body, {
            childList: true,
            subtree: true,
            attributes: true,
            attributeFilter: ['disabled', 'required', 'aria-required', 'aria-expanded', 'hidden', 'class'],
        });
    }
    window.__autonomMutationObserver = obs;
}
"""

READ_AND_DISCONNECT_MUTATION_OBSERVER_JS = """
() => {
    const events = window.__autonomMutationLog || [];
    if (window.__autonomMutationObserver) {
        window.__autonomMutationObserver.disconnect();
        window.__autonomMutationObserver = null;
    }
    window.__autonomMutationLog = [];
    return events;
}
"""


class BoundedMutationObserver:
    """Manages short-lived bounded DOM mutation tracking on Playwright pages."""

    async def attach(self, page: Page) -> None:
        try:
            await page.evaluate(SETUP_BOUNDED_MUTATION_OBSERVER_JS)
        except Exception as exc:
            logger.debug(f"Could not attach bounded MutationObserver: {exc}")

    async def collect_and_detach(self, page: Page) -> list[dict[str, Any]]:
        try:
            return await page.evaluate(READ_AND_DISCONNECT_MUTATION_OBSERVER_JS)
        except Exception as exc:
            logger.debug(f"Could not collect MutationObserver log: {exc}")
            return []


bounded_mutation_observer = BoundedMutationObserver()
