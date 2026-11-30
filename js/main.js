document.addEventListener('DOMContentLoaded', () => {
  // Mobile navigation toggle
  const menuBtn = document.querySelector('.menu-toggle');
  const navLinks = document.querySelector('.nav-links');
  if (menuBtn && navLinks) {
    menuBtn.setAttribute('aria-expanded', 'false');
    menuBtn.addEventListener('click', () => {
      const open = navLinks.classList.toggle('open');
      menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  }

  // Inline track row play/pause
  const audio = new Audio();
  let activeBtn = null;
  let isPlaying = false;

  const stopPlayback = () => {
    audio.pause();
    isPlaying = false;
    document.querySelectorAll('.track-row').forEach((r) => r.classList.remove('is-playing'));
    document.querySelectorAll('.track-row .play-btn').forEach((b) => (b.textContent = '▶'));
  };

  document.querySelectorAll('.track-row .play-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const row = btn.closest('.track-row');
      const src = row?.dataset.src || '';
      if (!src) return;

      if (activeBtn === btn && isPlaying) {
        stopPlayback();
        return;
      }

      stopPlayback();
      activeBtn = btn;
      row?.classList.add('is-playing');
      audio.src = src;
      audio.play().then(() => {
        isPlaying = true;
        btn.textContent = '❚❚';
      }).catch(() => {
        stopPlayback();
      });
    });
  });

  audio.addEventListener('ended', stopPlayback);

  // Cloudflare Worker Comment Submission (/api/note) & Public Reader Notes (/api/notes)
  const form = document.getElementById('comment-form');
  const status = document.getElementById('comment-status');
  const pieceId = document.querySelector('.vote-bar[data-vote-id]')?.dataset.voteId || '';
  const commentsSection = document.getElementById('comments');

  if (pieceId && commentsSection) {
    const subtitle = commentsSection.querySelector('.section-link');
    if (subtitle && subtitle.textContent.trim() === 'Sent directly via email') {
      subtitle.textContent = 'Moderated before posting';
    }

    if (form && !form.querySelector('input[name="private"]')) {
      const actions = form.querySelector('.form-actions');
      if (actions) {
        const label = document.createElement('label');
        label.className = 'form-checkbox';
        label.innerHTML =
          '<input type="checkbox" name="private" value="1"> <span>Keep this note private (don\'t publish)</span>';
        form.insertBefore(label, actions);
      }
    }

    const VISIBLE_LIMIT = 5;
    fetch(`/api/notes?id=${encodeURIComponent(pieceId)}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        const notes = Array.isArray(data?.notes) ? data.notes : [];
        if (notes.length === 0) return;

        const section = document.createElement('section');
        section.className = 'section';
        section.id = 'reader-notes';

        const head = document.createElement('div');
        head.className = 'section-head';
        const title = document.createElement('h2');
        title.className = 'section-title';
        title.textContent = `Reader Notes (${notes.length})`;
        head.appendChild(title);
        section.appendChild(head);

        const card = document.createElement('div');
        card.className = 'card reader-notes-list';

        const renderNote = (note) => {
          const item = document.createElement('article');
          item.className = 'reader-note';

          const meta = document.createElement('div');
          meta.className = 'reader-note-meta';

          const author = document.createElement('span');
          author.className = 'reader-note-author';
          author.textContent = note.name || 'Reader';

          const date = document.createElement('span');
          date.className = 'reader-note-date';
          if (note.created_at) {
            date.textContent = new Date(note.created_at).toLocaleDateString('en-US', {
              month: 'short',
              day: 'numeric',
              year: 'numeric',
            });
          }

          meta.appendChild(author);
          if (date.textContent) meta.appendChild(date);

          const body = document.createElement('p');
          body.className = 'reader-note-body';
          body.textContent = note.message || '';

          item.appendChild(meta);
          item.appendChild(body);
          return item;
        };

        notes.slice(0, VISIBLE_LIMIT).forEach((n) => card.appendChild(renderNote(n)));

        if (notes.length > VISIBLE_LIMIT) {
          const moreWrap = document.createElement('div');
          moreWrap.className = 'reader-notes-more-wrap';
          const moreBtn = document.createElement('button');
          moreBtn.type = 'button';
          moreBtn.className = 'btn btn-outline reader-notes-more';
          const remaining = notes.length - VISIBLE_LIMIT;
          moreBtn.textContent = `Show older notes (${remaining})`;
          moreBtn.addEventListener('click', () => {
            notes.slice(VISIBLE_LIMIT).forEach((n) => card.insertBefore(renderNote(n), moreWrap));
            moreWrap.remove();
          });
          moreWrap.appendChild(moreBtn);
          card.appendChild(moreWrap);
        }

        section.appendChild(card);
        commentsSection.parentNode.insertBefore(section, commentsSection);
      })
      .catch(() => {});
  }

  if (!form || !status) return;

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const submitBtn = form.querySelector('button[type="submit"]');
    const originalLabel = submitBtn.textContent;
    submitBtn.disabled = true;
    submitBtn.textContent = 'Sending...';
    status.className = 'form-status';
    status.textContent = '';

    try {
      const formData = new FormData(form);
      if (pieceId && !formData.get('piece_id')) {
        formData.set('piece_id', pieceId);
      }
      const res = await fetch('/api/note', {
        method: 'POST',
        body: formData,
      });
      const data = await res.json();
      if (res.ok && data.success) {
        status.className = 'form-status is-success';
        if (data.private) {
          status.textContent = 'Thank you — your private note has been sent.';
        } else if (pieceId) {
          status.textContent = 'Thank you — your note has been sent for approval.';
        } else {
          status.textContent = 'Thank you — your comment has been sent.';
        }
        form.reset();
      } else {
        status.className = 'form-status is-error';
        status.textContent = data.message || 'Could not send comment. Please try again.';
      }
    } catch (_) {
      status.className = 'form-status is-error';
      status.textContent = 'Could not send note. Please try again or email marvin@osmoticpoet.com.';
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = originalLabel;
    }
  });
});


// Archive Grid Pagination, Category Filters & Reading List
document.addEventListener('DOMContentLoaded', () => {
  const grid = document.querySelector('.media-grid[data-page-size]');
  const nav = document.getElementById('archive-pagination');
  if (grid && nav) {
    const pageSize = parseInt(grid.dataset.pageSize || '12', 10);
    const allCards = Array.from(grid.querySelectorAll('.media-card'));
    const filterBar = document.getElementById('poetry-filters') || document.getElementById('music-filters');
    const clearSavedBtn = document.getElementById('clear-saved');
    const prevBtn = document.getElementById('page-prev');
    const nextBtn = document.getElementById('page-next');
    const statusEl = document.getElementById('page-status');

    const sectionKey = window.location.pathname.startsWith('/music') ? 'music' : 'poetry';
    const savedKey = sectionKey === 'music' ? 'op_listening_list' : 'op_reading_list';
    const filteredListKey = sectionKey === 'music' ? 'op_filtered_tracks' : 'op_filtered_poems';
    const listLabel = sectionKey === 'music' ? 'Listening List' : 'Reading List';
    const itemNoun = sectionKey === 'music' ? 'tracks' : 'poems';
    const singularNoun = sectionKey === 'music' ? 'track' : 'poem';
    let savedSet = new Set();
    try {
      const rawSaved = JSON.parse(localStorage.getItem(savedKey) || '[]');
      if (Array.isArray(rawSaved)) savedSet = new Set(rawSaved);
    } catch (_) {}

    const params = new URLSearchParams(window.location.search);
    let activeFilter = params.get('saved') === '1'
      ? '__saved__'
      : (params.get('tag') || '__all__');
    const initialPage = parseInt(params.get('page') || '1', 10) || 1;
    let currentPage = initialPage;

    const getCardTags = (card) => (card.dataset.tags || '').split('|').filter(Boolean);

    const updateFilterCounts = () => {
      if (!filterBar) return;
      filterBar.querySelectorAll('.filter-pill[data-filter]').forEach((pill) => {
        const key = pill.dataset.filter;
        if (key === '__saved__') {
          const span = pill.querySelector('.saved-count');
          if (span) span.textContent = String(savedSet.size);
          return;
        }
        const span = pill.querySelector('.filter-count');
        if (!span) return;
        const count = key === '__all__'
          ? allCards.length
          : allCards.filter((c) => getCardTags(c).includes(key)).length;
        span.textContent = `(${count})`;
      });
      if (clearSavedBtn) {
        clearSavedBtn.hidden = savedSet.size === 0;
      }
    };

    const syncCardCheckboxes = () => {
      allCards.forEach((card) => {
        const box = card.querySelector('.card-select');
        const stem = card.dataset.stem || '';
        if (!box || !stem) return;
        const isSaved = savedSet.has(stem);
        box.classList.toggle('is-selected', isSaved);
        box.setAttribute('aria-checked', isSaved ? 'true' : 'false');
      });
    };

    const getFilteredCards = () => {
      if (activeFilter === '__all__' || !filterBar) return allCards;
      if (activeFilter === '__saved__') {
        return allCards.filter((c) => savedSet.has(c.dataset.stem || ''));
      }
      return allCards.filter((c) => getCardTags(c).includes(activeFilter));
    };

    const syncUrlAndSession = (filtered) => {
      const url = new URL(window.location.href);
      if (currentPage > 1) url.searchParams.set('page', String(currentPage));
      else url.searchParams.delete('page');
      url.searchParams.delete('q');
      if (activeFilter === '__saved__') {
        url.searchParams.set('saved', '1');
        url.searchParams.delete('tag');
      } else if (activeFilter !== '__all__') {
        url.searchParams.set('tag', activeFilter);
        url.searchParams.delete('saved');
      } else {
        url.searchParams.delete('tag');
        url.searchParams.delete('saved');
      }
      const nextUrl = url.pathname + url.search + url.hash;
      history.replaceState(null, '', nextUrl);
      try {
        sessionStorage.setItem(`op_last_archive:${sectionKey}`, nextUrl);
        if (activeFilter === '__all__') {
          sessionStorage.removeItem(filteredListKey);
        } else {
          const list = filtered.map((c) => ({
            stem: c.dataset.stem || '',
            title: c.querySelector('.media-card-title')?.textContent?.trim() || '',
          })).filter((item) => item.stem);
          sessionStorage.setItem(filteredListKey, JSON.stringify(list));
        }
      } catch (_) {}
    };

    let emptyMsg = null;

    const renderPage = (page) => {
      const filtered = getFilteredCards();
      const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
      currentPage = Math.max(1, Math.min(totalPages, page));
      const start = (currentPage - 1) * pageSize;
      const end = start + pageSize;
      const visibleSet = new Set(filtered.slice(start, end));

      allCards.forEach((card) => {
        card.style.display = visibleSet.has(card) ? '' : 'none';
      });

      if (filtered.length === 0) {
        if (!emptyMsg) {
          emptyMsg = document.createElement('p');
          emptyMsg.className = 'poem-stanza muted';
          grid.after(emptyMsg);
        }
        emptyMsg.textContent = activeFilter === '__saved__'
          ? `Your ${listLabel} is empty. Click the checkmark on any ${singularNoun} cover to add it.`
          : `No ${itemNoun} found in this category.`;
        emptyMsg.hidden = false;
      } else if (emptyMsg) {
        emptyMsg.hidden = true;
      }

      nav.hidden = filtered.length <= pageSize;
      statusEl.textContent = `Page ${currentPage} of ${totalPages}`;
      prevBtn.disabled = currentPage === 1;
      nextBtn.disabled = currentPage === totalPages;

      if (filterBar) {
        filterBar.querySelectorAll('.filter-pill[data-filter]').forEach((pill) => {
          pill.classList.toggle('is-active', pill.dataset.filter === activeFilter);
        });
      }

      syncUrlAndSession(filtered);
    };

    if (filterBar) {
      filterBar.addEventListener('click', (e) => {
        const pill = e.target.closest('.filter-pill[data-filter]');
        if (!pill) return;
        activeFilter = pill.dataset.filter || '__all__';
        renderPage(1);
      });
    }

    if (clearSavedBtn) {
      clearSavedBtn.addEventListener('click', () => {
        savedSet.clear();
        try { localStorage.removeItem(savedKey); } catch (_) {}
        syncCardCheckboxes();
        updateFilterCounts();
        if (activeFilter === '__saved__') {
          activeFilter = '__all__';
        }
        renderPage(1);
      });
    }

    grid.addEventListener('click', (e) => {
      const box = e.target.closest('.card-select');
      if (!box) return;
      e.preventDefault();
      e.stopPropagation();
      const card = box.closest('.media-card');
      const stem = card?.dataset.stem || '';
      if (!stem) return;
      if (savedSet.has(stem)) savedSet.delete(stem);
      else savedSet.add(stem);
      try { localStorage.setItem(savedKey, JSON.stringify(Array.from(savedSet))); } catch (_) {}
      syncCardCheckboxes();
      updateFilterCounts();
      if (activeFilter === '__saved__') {
        renderPage(currentPage);
      }
    });

    grid.addEventListener('keydown', (e) => {
      if (e.key !== ' ' && e.key !== 'Enter') return;
      const box = e.target.closest('.card-select');
      if (!box) return;
      e.preventDefault();
      e.stopPropagation();
      box.click();
    });

    prevBtn.addEventListener('click', () => {
      renderPage(currentPage - 1);
      grid.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
    nextBtn.addEventListener('click', () => {
      renderPage(currentPage + 1);
      grid.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });

    syncCardCheckboxes();
    updateFilterCounts();
    renderPage(initialPage);
  }

  // Smart "Previous page" breadcrumb & filtered Previous/Next Poem nav
  const breadcrumb = document.querySelector('a.breadcrumb');
  if (breadcrumb) {
    const sectionKey = window.location.pathname.startsWith('/music') ? 'music' : 'poetry';
    let backUrl = '';
    try {
      if (document.referrer) {
        const ref = new URL(document.referrer);
        if (
          ref.origin === window.location.origin &&
          (ref.pathname === `/${sectionKey}` ||
            ref.pathname === `/${sectionKey}/` ||
            ref.pathname === `/${sectionKey}/index.html`)
        ) {
          backUrl = ref.pathname + ref.search + ref.hash;
        }
      }
      if (!backUrl) {
        const saved = sessionStorage.getItem(`op_last_archive:${sectionKey}`);
        if (saved) backUrl = saved;
      }
    } catch (_) {}
    if (backUrl) {
      breadcrumb.setAttribute('href', backUrl);
    }

    const filteredListKey = sectionKey === 'music' ? 'op_filtered_tracks' : 'op_filtered_poems';
    const pieceLabel = sectionKey === 'music' ? 'Track' : 'Poem';
    try {
      const rawList = sessionStorage.getItem(filteredListKey);
      const pieceNav = document.querySelector('.piece-nav');
      if (rawList && pieceNav) {
        const list = JSON.parse(rawList);
        const currentSlug = window.location.pathname
          .replace(new RegExp(`^/${sectionKey}/`), '')
          .replace(/\.html$/, '');
        const idx = Array.isArray(list) ? list.findIndex((p) => p.stem === currentSlug) : -1;
        if (idx !== -1) {
          const prev = idx > 0 ? list[idx - 1] : null;
          const next = idx + 1 < list.length ? list[idx + 1] : null;
          pieceNav.innerHTML = '';
          const makeBtn = (item, label, isNext) => {
            const el = document.createElement(item ? 'a' : 'span');
            el.className = item ? 'piece-nav-btn' : 'piece-nav-btn is-disabled';
            el.textContent = isNext ? `${label} \u2192` : `\u2190 ${label}`;
            if (item) {
              el.href = item.stem;
              if (item.title) el.title = item.title;
            } else {
              el.setAttribute('aria-disabled', 'true');
            }
            return el;
          };
          pieceNav.appendChild(makeBtn(prev, `Previous ${pieceLabel}`, false));
          pieceNav.appendChild(makeBtn(next, `Next ${pieceLabel}`, true));
        }
      }
    } catch (_) {}
  }
});

// Thumbs Up / Down Counter
document.addEventListener('DOMContentLoaded', () => {
  const bar = document.querySelector('.vote-bar[data-vote-id]');
  if (!bar) return;

  const id = bar.dataset.voteId;
  const upBtn = bar.querySelector('[data-vote="up"]');
  const downBtn = bar.querySelector('[data-vote="down"]');
  const upCount = upBtn?.querySelector('.vote-count');
  const downCount = downBtn?.querySelector('.vote-count');
  if (!id || !upBtn || !downBtn || !upCount || !downCount) return;

  const storageKey = `op_vote:${id}`;
  let currentVote = '';
  try {
    currentVote = localStorage.getItem(storageKey) || '';
  } catch (_) {}

  const renderState = (up, down) => {
    upCount.textContent = String(up);
    downCount.textContent = String(down);
    upBtn.classList.toggle('is-active', currentVote === 'up');
    downBtn.classList.toggle('is-active', currentVote === 'down');
    upBtn.setAttribute('aria-pressed', currentVote === 'up' ? 'true' : 'false');
    downBtn.setAttribute('aria-pressed', currentVote === 'down' ? 'true' : 'false');
  };

  renderState(0, 0);

  fetch(`/api/votes?id=${encodeURIComponent(id)}`)
    .then((r) => (r.ok ? r.json() : null))
    .then((data) => {
      if (data && typeof data.up === 'number' && typeof data.down === 'number') {
        renderState(data.up, data.down);
      }
    })
    .catch(() => {});

  let busy = false;
  const castVote = async (choice) => {
    if (busy) return;
    busy = true;
    const prev = currentVote;
    const next = prev === choice ? '' : choice;
    const curUp = parseInt(upCount.textContent || '0', 10) || 0;
    const curDown = parseInt(downCount.textContent || '0', 10) || 0;
    const optUp = Math.max(0, curUp + (next === 'up' ? 1 : 0) - (prev === 'up' ? 1 : 0));
    const optDown = Math.max(0, curDown + (next === 'down' ? 1 : 0) - (prev === 'down' ? 1 : 0));

    currentVote = next;
    renderState(optUp, optDown);

    try {
      const res = await fetch('/api/votes', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id, prev, next }),
      });
      if (res.ok) {
        const data = await res.json();
        try {
          if (next) localStorage.setItem(storageKey, next);
          else localStorage.removeItem(storageKey);
        } catch (_) {}
        if (typeof data.up === 'number' && typeof data.down === 'number') {
          renderState(data.up, data.down);
        }
      } else {
        currentVote = prev;
        renderState(curUp, curDown);
      }
    } catch (_) {
      currentVote = prev;
      renderState(curUp, curDown);
    } finally {
      busy = false;
    }
  };

  upBtn.addEventListener('click', () => castVote('up'));
  downBtn.addEventListener('click', () => castVote('down'));
});

// Casual Copy & Right-Click Deterrents
document.addEventListener('contextmenu', (e) => {
  if (e.target.closest('.piece-cover, .media-card-img, .bio-photo, .piece-video, .poem-stanza, .piece-title')) {
    e.preventDefault();
  }
});

document.addEventListener('dragstart', (e) => {
  if (e.target instanceof HTMLImageElement) {
    e.preventDefault();
  }
});

['copy', 'cut'].forEach((evt) => {
  document.addEventListener(evt, (e) => {
    if (!e.target.closest('input, textarea')) {
      e.preventDefault();
    }
  });
});

// Sitewide Header Search
(() => {
  const navInner = document.querySelector('.site-header .nav-inner');
  if (!navInner) return;

  const wrap = document.createElement('div');
  wrap.className = 'site-search';
  wrap.innerHTML = `
    <svg class="site-search-icon" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
    <input class="site-search-input" type="search" placeholder="Search poems, music, topics..." aria-label="Search site" autocomplete="off">
    <div class="site-search-results" hidden></div>
  `;

  const menuToggle = navInner.querySelector('.menu-toggle');
  if (menuToggle) {
    navInner.insertBefore(wrap, menuToggle);
  } else {
    navInner.appendChild(wrap);
  }

  const input = wrap.querySelector('.site-search-input');
  const resultsBox = wrap.querySelector('.site-search-results');
  let indexCache = null;
  let indexPromise = null;

  const loadIndex = () => {
    if (indexCache) return Promise.resolve(indexCache);
    if (!indexPromise) {
      indexPromise = fetch('/search-index.json')
        .then((r) => (r.ok ? r.json() : []))
        .then((data) => {
          indexCache = Array.isArray(data) ? data : [];
          return indexCache;
        })
        .catch(() => []);
    }
    return indexPromise;
  };

  const makeSnippet = (text, q) => {
    if (!text) return '';
    const idx = text.toLowerCase().indexOf(q);
    if (idx === -1) return text.slice(0, 95) + (text.length > 95 ? '...' : '');
    const start = Math.max(0, idx - 30);
    const end = Math.min(text.length, idx + q.length + 65);
    return (start > 0 ? '...' : '') + text.slice(start, end) + (end < text.length ? '...' : '');
  };

  const renderResults = (qRaw) => {
    const q = qRaw.trim().toLowerCase();
    if (q.length < 2) {
      resultsBox.hidden = true;
      resultsBox.innerHTML = '';
      return;
    }
    const terms = q.split(/\s+/).filter(Boolean);
    const scored = [];
    for (const item of indexCache || []) {
      const titleL = (item.title || '').toLowerCase();
      const tagsL = (item.tags || []).join(' ').toLowerCase();
      const textL = (item.text || '').toLowerCase();
      const combined = `${titleL} ${tagsL} ${textL}`;
      if (!terms.every((t) => combined.includes(t))) continue;

      let score = 0;
      if (titleL === q) score += 100;
      else if (titleL.includes(q)) score += 50;
      else if (terms.every((t) => titleL.includes(t))) score += 30;
      if (tagsL.includes(q)) score += 20;
      if (item.type === 'Page' || item.type === 'Collection') score += 10;
      if (textL.includes(q)) score += 5;
      scored.push({ item, score });
    }
    scored.sort((a, b) => b.score - a.score);
    const top = scored.slice(0, 10);

    resultsBox.innerHTML = '';
    if (!top.length) {
      const empty = document.createElement('div');
      empty.className = 'site-search-empty';
      empty.textContent = 'No matching poems, songs, or pages found.';
      resultsBox.appendChild(empty);
    } else {
      for (const { item } of top) {
        const a = document.createElement('a');
        a.className = 'site-search-item';
        a.href = item.url;
        const head = document.createElement('div');
        head.className = 'site-search-item-head';
        const titleEl = document.createElement('span');
        titleEl.className = 'site-search-item-title';
        titleEl.textContent = item.title;
        const badge = document.createElement('span');
        badge.className = 'site-search-badge';
        badge.textContent = item.type;
        head.appendChild(titleEl);
        head.appendChild(badge);
        a.appendChild(head);
        const snip = makeSnippet(item.text || (item.tags || []).join(', '), terms[0] || q);
        if (snip) {
          const snipEl = document.createElement('div');
          snipEl.className = 'site-search-snippet';
          snipEl.textContent = snip;
          a.appendChild(snipEl);
        }
        resultsBox.appendChild(a);
      }
    }
    resultsBox.hidden = false;
  };

  input.addEventListener('focus', () => {
    loadIndex().then(() => {
      if (input.value.trim().length >= 2) renderResults(input.value);
    });
  });

  input.addEventListener('input', () => {
    loadIndex().then(() => renderResults(input.value));
  });

  input.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      resultsBox.hidden = true;
      input.blur();
    } else if (e.key === 'Enter') {
      const first = resultsBox.querySelector('.site-search-item');
      if (first) {
        e.preventDefault();
        window.location.href = first.getAttribute('href');
      }
    }
  });

  document.addEventListener('click', (e) => {
    if (!wrap.contains(e.target)) {
      resultsBox.hidden = true;
    }
  });
})();
