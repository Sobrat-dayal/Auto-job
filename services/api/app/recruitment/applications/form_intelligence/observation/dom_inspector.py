"""Comprehensive Structural DOM Inspector supporting forms, shadow DOM, iframes, widgets, and validation rules (Stage 32)."""

from __future__ import annotations

import logging
from typing import Any, Optional
from urllib.parse import urlparse

from playwright.async_api import Frame, Page

logger = logging.getLogger("autonom.recruitment.applications.form_intelligence.observation.dom")


EXTRACT_STAGE32_DOM_JS = """
() => {
    const controls = [];
    const shadowInventory = [];
    const autosaveSignals = [];
    const seen = new Set();
    let orderCounter = 0;

    function getText(el) {
        if (!el) return '';
        return (el.innerText || el.textContent || '').replace(/\\s+/g, ' ').trim();
    }

    function isNodeVisible(el) {
        if (!el || el.nodeType !== 1) return false;
        const style = window.getComputedStyle(el);
        if (!style || style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        if (el.hasAttribute('hidden') || el.getAttribute('aria-hidden') === 'true') {
            return false;
        }
        return true;
    }

    function getSectionContext(el) {
        let cur = el.parentElement;
        while (cur && cur !== document.body) {
            if (cur.tagName === 'FIELDSET') {
                const leg = cur.querySelector(':scope > legend');
                if (leg) return getText(leg);
            }
            if (cur.getAttribute('data-section')) return cur.getAttribute('data-section');
            if (cur.getAttribute('role') === 'region' && cur.getAttribute('aria-label')) {
                return cur.getAttribute('aria-label');
            }
            const heading = cur.querySelector(':scope > h1, :scope > h2, :scope > h3, :scope > h4');
            if (heading) return getText(heading);
            cur = cur.parentElement;
        }
        return null;
    }

    function resolveLabelCandidates(el, rootDoc) {
        const labels = [];
        const doc = rootDoc || document;

        // 1. Native label[for]
        if (el.id) {
            try {
                const escId = CSS.escape(el.id);
                const lbl = doc.querySelector(`label[for="${escId}"]`);
                if (lbl) {
                    const txt = getText(lbl);
                    const star = Boolean(lbl.querySelector('.required, .req, [aria-hidden="true"]') && txt.includes('*')) || txt.endsWith('*');
                    labels.push({ source: 'native_for', text: txt, has_required_marker: star });
                }
            } catch (e) {}
        }

        // 2. Wrapping label
        const parentLabel = el.closest('label');
        if (parentLabel) {
            // exclude inner option text if possible by cloning
            const clone = parentLabel.cloneNode(true);
            const innerInputs = clone.querySelectorAll('input, select, textarea');
            innerInputs.forEach(n => n.remove());
            const txt = (clone.textContent || '').replace(/\\s+/g, ' ').trim();
            if (txt) {
                labels.push({ source: 'wrapping_label', text: txt, has_required_marker: txt.includes('*') });
            }
        }

        // 3. aria-labelledby
        const labelledBy = el.getAttribute('aria-labelledby');
        if (labelledBy) {
            const parts = labelledBy.split(/\\s+/).map(id => {
                const target = doc.getElementById ? doc.getElementById(id) : document.getElementById(id);
                return target ? getText(target) : '';
            }).filter(Boolean);
            if (parts.length) {
                const txt = parts.join(' ');
                labels.push({ source: 'aria_labelledby', text: txt, has_required_marker: txt.includes('*') });
            }
        }

        // 4. aria-label
        const ariaLabel = el.getAttribute('aria-label');
        if (ariaLabel && ariaLabel.trim()) {
            labels.push({ source: 'aria_label', text: ariaLabel.trim(), has_required_marker: ariaLabel.includes('*') });
        }

        // 5. Fieldset legend (especially for radio/checkbox groups)
        const fs = el.closest('fieldset');
        if (fs) {
            const leg = fs.querySelector('legend');
            if (leg) {
                const txt = getText(leg);
                labels.push({ source: 'legend', text: txt, has_required_marker: txt.includes('*') });
            }
        }

        // 6. Helper / aria-describedby
        let helperText = null;
        const describedBy = el.getAttribute('aria-describedby');
        if (describedBy) {
            const parts = describedBy.split(/\\s+/).map(id => {
                const target = doc.getElementById ? doc.getElementById(id) : document.getElementById(id);
                return target ? getText(target) : '';
            }).filter(Boolean);
            if (parts.length) helperText = parts.join(' ');
        }
        if (!helperText && el.parentElement) {
            const hint = el.parentElement.querySelector('.help-text, .hint, .description, small');
            if (hint) helperText = getText(hint);
        }

        // 7. Data/Title/Placeholder fallback
        if (el.getAttribute('data-question-label')) {
            labels.push({ source: 'data_attribute', text: el.getAttribute('data-question-label'), has_required_marker: false });
        }
        if (el.getAttribute('placeholder')) {
            labels.push({ source: 'placeholder', text: el.getAttribute('placeholder'), has_required_marker: false });
        }
        if (el.getAttribute('title')) {
            labels.push({ source: 'title_attr', text: el.getAttribute('title'), has_required_marker: false });
        }

        return { labels, helperText };
    }

    function extractOptions(el, rootDoc) {
        const opts = [];
        const doc = rootDoc || document;
        const tag = el.tagName.toLowerCase();
        if (tag === 'select') {
            Array.from(el.options || []).forEach((o, idx) => {
                const grp = o.parentElement && o.parentElement.tagName === 'OPTGROUP' ? o.parentElement.label : null;
                opts.push({
                    label: (o.text || '').trim(),
                    value: o.value,
                    group: grp,
                    disabled: Boolean(o.disabled),
                    order_index: idx,
                });
            });
        } else if (el.getAttribute('role') === 'combobox' || el.getAttribute('aria-haspopup') === 'listbox') {
            const listId = el.getAttribute('aria-controls') || el.getAttribute('aria-owns');
            if (listId) {
                const listEl = doc.getElementById ? doc.getElementById(listId) : document.getElementById(listId);
                if (listEl) {
                    const items = listEl.querySelectorAll('[role="option"], li');
                    Array.from(items).forEach((item, idx) => {
                        opts.push({
                            label: getText(item),
                            value: item.getAttribute('data-value') || item.getAttribute('value') || getText(item),
                            group: item.getAttribute('data-group') || null,
                            disabled: item.getAttribute('aria-disabled') === 'true',
                            order_index: idx,
                        });
                    });
                }
            }
            // Check data-options JSON if cleanly annotated
            const rawOpts = el.getAttribute('data-options');
            if (rawOpts && opts.length === 0) {
                try {
                    const parsed = JSON.parse(rawOpts);
                    if (Array.isArray(parsed)) {
                        parsed.forEach((p, idx) => {
                            if (typeof p === 'string') {
                                opts.push({ label: p, value: p, group: null, disabled: false, order_index: idx });
                            } else if (p && typeof p === 'object') {
                                opts.push({
                                    label: p.label || String(p.value || ''),
                                    value: String(p.value || p.label || ''),
                                    group: p.group || null,
                                    disabled: Boolean(p.disabled),
                                    order_index: idx,
                                });
                            }
                        });
                    }
                } catch (e) {}
            }
        }
        return opts;
    }

    function extractNodeList(root, inShadow, shadowHostChain) {
        const selector = 'input, select, textarea, button, a[href], [role="combobox"], [role="textbox"], [role="checkbox"], [role="radio"], [role="radiogroup"], [role="button"], [data-dropzone], [data-custom-control]';
        const elements = Array.from(root.querySelectorAll(selector));

        for (const el of elements) {
            if (seen.has(el)) continue;
            seen.add(el);

            const tag = el.tagName.toLowerCase();
            const typeAttr = (el.getAttribute('type') || '').toLowerCase();
            if (typeAttr === 'hidden') continue;

            // Detect form ownership
            const parentForm = el.closest('form');
            const formId = parentForm ? (parentForm.id || parentForm.getAttribute('name') || 'form') : null;
            if (parentForm && parentForm.getAttribute('data-autosave') === 'true') {
                if (!autosaveSignals.includes('form[data-autosave=true]')) {
                    autosaveSignals.push('form[data-autosave=true]');
                }
            }
            if (el.getAttribute('data-autosave') === 'true' || (el.getAttribute('onchange') || '').toLowerCase().includes('save')) {
                autosaveSignals.push(`control_autosave:${el.id || el.name || tag}`);
            }

            // Skip individual radio buttons here if handled by group OR capture group metadata cleanly
            const role = el.getAttribute('role') || '';
            const rect = el.getBoundingClientRect();
            const visible = isNodeVisible(el) && (rect.width > 0 || rect.height > 0 || typeAttr === 'file');

            const { labels, helperText } = resolveLabelCandidates(el, root.nodeType === 9 ? root : document);
            const opts = extractOptions(el, root.nodeType === 9 ? root : document);

            const attrs = {};
            for (const attr of el.attributes) {
                attrs[attr.name] = String(attr.value).slice(0, 300);
            }

            // Conditional attributes check (declarative reveal rules only, not ARIA listbox refs)
            const conditionalAttrs = {};
            ['data-show-if', 'data-depends-on', 'data-condition'].forEach(k => {
                if (el.hasAttribute(k)) conditionalAttrs[k] = el.getAttribute(k);
            });

            // Check nearby container conditions
            const condWrap = el.closest('[data-show-if], [data-depends-on], [data-condition]');
            if (condWrap && condWrap !== el) {
                ['data-show-if', 'data-depends-on', 'data-condition'].forEach(k => {
                    if (condWrap.hasAttribute(k)) conditionalAttrs['parent_' + k] = condWrap.getAttribute(k);
                });
            }

            controls.push({
                order_index: orderCounter++,
                tag,
                type_attr: typeAttr,
                role,
                id_attr: el.id || null,
                name_attr: el.getAttribute('name') || null,
                text: getText(el).slice(0, 200),
                test_id: el.getAttribute('data-testid') || el.getAttribute('data-automation-id') || null,
                form_id: formId,
                section_name: getSectionContext(el),
                visible,
                enabled: !el.disabled && el.getAttribute('aria-disabled') !== 'true',
                required_attr: Boolean(el.required),
                aria_required: el.getAttribute('aria-required') === 'true',
                minlength: el.getAttribute('minlength'),
                maxlength: el.getAttribute('maxlength'),
                pattern: el.getAttribute('pattern'),
                min: el.getAttribute('min'),
                max: el.getAttribute('max'),
                accept: el.getAttribute('accept'),
                autocomplete: el.getAttribute('autocomplete'),
                multiple: Boolean(el.multiple),
                checked: Boolean(el.checked || el.getAttribute('aria-checked') === 'true'),
                labels,
                helper_text: helperText,
                options: opts,
                conditional_attrs: conditionalAttrs,
                is_in_shadow_dom: inShadow,
                shadow_host_chain: shadowHostChain,
                attributes: attrs,
                bounding_box: {
                    left: Math.round(rect.left),
                    top: Math.round(rect.top),
                    width: Math.round(rect.width),
                    height: Math.round(rect.height),
                },
            });
        }

        // Detect custom Web Components and traverse Open Shadow DOM
        const allNodes = Array.from(root.querySelectorAll('*'));
        for (const host of allNodes) {
            const isCustomTag = host.tagName.includes('-');
            if (host.shadowRoot) {
                shadowInventory.push({
                    host_tag: host.tagName.toLowerCase(),
                    host_id: host.id || null,
                    mode: 'open',
                    accessible: true,
                });
                extractNodeList(host.shadowRoot, true, [...shadowHostChain, host.tagName.toLowerCase()]);
            } else if (isCustomTag || host.getAttribute('data-shadow-mode') === 'closed') {
                // Likely closed shadow root or custom web component without open shadowRoot
                const rect = host.getBoundingClientRect();
                shadowInventory.push({
                    host_tag: host.tagName.toLowerCase(),
                    host_id: host.id || null,
                    mode: 'closed_or_opaque',
                    accessible: false,
                    bounding_box: {
                        left: Math.round(rect.left),
                        top: Math.round(rect.top),
                        width: Math.round(rect.width),
                        height: Math.round(rect.height),
                    },
                });
            }
        }
    }

    extractNodeList(document, false, []);

    // Group visible sections / steps markers
    const stepMarkers = Array.from(document.querySelectorAll('[data-step], .form-step, [aria-current="step"]')).map(el => ({
        step_key: el.getAttribute('data-step') || el.id || null,
        step_name: el.getAttribute('data-step-name') || getText(el).slice(0, 80),
        is_current: el.getAttribute('aria-current') === 'step' || el.classList.contains('active') || isNodeVisible(el),
        visible: isNodeVisible(el),
    }));

    // Check autosave text notes on page
    const bodyText = (document.body ? document.body.innerText : '').toLowerCase();
    if (bodyText.includes('progress is saved automatically') || bodyText.includes('autosaved')) {
        autosaveSignals.push('visible_autosave_notice');
    }

    return {
        page_url: window.location.href,
        page_title: document.title,
        viewport: {
            width: window.innerWidth,
            height: window.innerHeight,
            device_pixel_ratio: window.devicePixelRatio || 1.0,
            scroll_x: Math.round(window.scrollX || 0),
            scroll_y: Math.round(window.scrollY || 0),
            zoom_level: Math.round(((window.outerWidth || window.innerWidth) / Math.max(1, window.innerWidth)) * 100) / 100,
        },
        controls,
        shadow_inventory: shadowInventory,
        autosave_signals: autosaveSignals,
        step_markers: stepMarkers,
    };
}
"""


class StructuralDOMInspector:
    """Inspects Playwright pages and accessible frames for application form DOM structures."""

    async def inspect_page(self, page: Page) -> dict[str, Any]:
        """Inspects main frame and all same-origin accessible iframes."""
        main_data = await self._inspect_frame(page.main_frame, is_main=True)
        iframe_inventory: list[dict[str, Any]] = []
        all_controls: list[dict[str, Any]] = list(main_data.get("controls", []))
        all_shadows: list[dict[str, Any]] = list(main_data.get("shadow_inventory", []))
        all_autosave: list[str] = list(main_data.get("autosave_signals", []))

        main_origin = self._extract_origin(page.url)

        for idx, frame in enumerate(page.frames):
            if frame == page.main_frame:
                continue
            frame_url = frame.url or "about:blank"
            frame_origin = self._extract_origin(frame_url)
            is_same_origin = (
                frame_origin == main_origin
                or frame_url.startswith("about:")
                or frame_url.startswith("data:")
                or frame_origin == ""
            )

            if not is_same_origin:
                iframe_inventory.append({
                    "frame_index": idx,
                    "url": frame_url,
                    "origin": frame_origin,
                    "same_origin": False,
                    "accessible": False,
                    "limitation": "Cross-origin iframe isolation enforced; internals not accessed.",
                })
                continue

            try:
                sub_data = await self._inspect_frame(frame, is_main=False, frame_origin=frame_origin or main_origin)
                sub_controls = sub_data.get("controls", [])
                for c in sub_controls:
                    c["iframe_origin"] = frame_origin or main_origin or "same-origin-frame"
                    c["iframe_accessible"] = True
                all_controls.extend(sub_controls)
                all_shadows.extend(sub_data.get("shadow_inventory", []))
                all_autosave.extend(sub_data.get("autosave_signals", []))
                iframe_inventory.append({
                    "frame_index": idx,
                    "url": frame_url,
                    "origin": frame_origin or main_origin,
                    "same_origin": True,
                    "accessible": True,
                    "controls_found": len(sub_controls),
                })
            except Exception as exc:
                logger.info(f"Iframe '{frame_url}' inaccessible during DOM inspection: {exc}")
                iframe_inventory.append({
                    "frame_index": idx,
                    "url": frame_url,
                    "origin": frame_origin,
                    "same_origin": is_same_origin,
                    "accessible": False,
                    "limitation": f"Frame evaluation blocked or detached: {str(exc)[:120]}",
                })

        return {
            "page_url": main_data.get("page_url", page.url),
            "page_title": main_data.get("page_title", ""),
            "viewport": main_data.get("viewport", {}),
            "controls": all_controls,
            "iframe_inventory": iframe_inventory,
            "shadow_inventory": all_shadows,
            "autosave_signals": list(dict.fromkeys(all_autosave)),
            "step_markers": main_data.get("step_markers", []),
        }

    async def _inspect_frame(
        self,
        frame: Frame,
        is_main: bool = True,
        frame_origin: Optional[str] = None,
    ) -> dict[str, Any]:
        data = await frame.evaluate(EXTRACT_STAGE32_DOM_JS)
        for c in data.get("controls", []):
            c["iframe_origin"] = None if is_main else (frame_origin or "same-origin")
            c["iframe_accessible"] = True
        return data

    @staticmethod
    def _extract_origin(url: str) -> str:
        try:
            parsed = urlparse(url)
            if parsed.scheme and parsed.netloc:
                return f"{parsed.scheme}://{parsed.netloc}"
        except Exception:
            pass
        return ""


structural_dom_inspector = StructuralDOMInspector()
