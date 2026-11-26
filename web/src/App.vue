<script setup>
import { computed, onMounted, ref } from 'vue'
import { apiClient } from './api.js'
import { messages } from './i18n.js'
import DocsSection from './components/DocsSection.vue'
import TicketModal from './components/TicketModal.vue'

const lang = ref(localStorage.getItem('ams_lang') || 'vi')
const t = computed(() => messages[lang.value] || messages.en)

function setLang(next) {
  lang.value = next
  localStorage.setItem('ams_lang', next)
}

// Default to '' so Vite's /api proxy works out-of-the-box, or allow custom URL (e.g. http://127.0.0.1:8015)
const apiUrlInput = ref(localStorage.getItem('ams_api_url') || '')
const activeBaseUrl = ref(apiUrlInput.value)

const healthState = ref({ status: 'checking', ticket_count: 0, embedding_model: '', version: '' })
const categories = ref([])
const selectedCategoryDetail = ref(null)
const activeTab = ref('classify')

// Ticket modal state
const modalTicket = ref(null)
const modalError = ref('')

async function loadInitialData() {
  healthState.value = { status: 'checking', ticket_count: 0, embedding_model: '', version: '' }
  try {
    const [h, cats] = await Promise.all([
      apiClient.health(activeBaseUrl.value),
      apiClient.categories(activeBaseUrl.value),
    ])
    healthState.value = { ...h, status: 'ok' }
    categories.value = cats
    if (cats.length > 0 && !selectedCategoryDetail.value) {
      inspectCategory(cats[0].id)
    }
  } catch {
    healthState.value = { status: 'error', ticket_count: 0, embedding_model: '', version: '' }
  }
}

function applyApiUrl() {
  activeBaseUrl.value = apiUrlInput.value.trim()
  localStorage.setItem('ams_api_url', activeBaseUrl.value)
  loadInitialData()
}

// --- Classify state ---
const clsTitle = ref('Stale HTML served on public site after page activation')
const clsDesc = ref(
  'Authors activated /content/brand/us/en/home and verified Publish 4503 updated, but external visitors still see yesterday banner on public domain.',
)
const clsLoading = ref(false)
const clsError = ref('')
const clsResult = ref(null)

function applyPreset(kind) {
  clsResult.value = null
  clsError.value = ''
  if (kind === 'cache') {
    clsTitle.value = 'Stale HTML served on public site after page activation'
    clsDesc.value =
      'Authors activated /content/brand/us/en/home and verified Publish 4503 updated, but external visitors still see yesterday banner on public domain.'
  } else if (kind === 'oak') {
    clsTitle.value = 'Search API latency jumps to 14s with traversed more than 100000 nodes'
    clsDesc.value =
      'Site-wide article search slows down under peak load; error.log floods with TraversingCursor traversed 100000 nodes on cq:Page.'
  } else if (kind === 'saml') {
    clsTitle.value = 'Corporate users stuck in ERR_TOO_MANY_REDIRECTS loop on Okta SSO'
    clsDesc.value =
      'After authenticating on Okta, browser POSTs to /saml_login and redirects infinitely back and forth.'
  } else if (kind === 'ood') {
    clsTitle.value = '3rd floor office espresso machine leaking water under tray'
    clsDesc.value =
      'Facilities request: kitchen coffee grinder makes loud buzzing noise and puddles on counter.'
  }
}

async function runClassify() {
  clsLoading.value = true
  clsError.value = ''
  try {
    clsResult.value = await apiClient.classify(activeBaseUrl.value, {
      title: clsTitle.value,
      description: clsDesc.value,
    })
  } catch (err) {
    clsError.value = err.message || String(err)
  } finally {
    clsLoading.value = false
  }
}

// --- Hybrid Search state ---
const searchQueryText = ref('visitors still see old banner after page publish\ndispatcher statfileslevel invalidate html')
const searchCategory = ref('')
const searchLimit = ref(10)
const searchLoading = ref(false)
const searchError = ref('')
const searchResults = ref([])

async function runSearch() {
  const lines = searchQueryText.value
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean)
  if (lines.length === 0) return

  searchLoading.value = true
  searchError.value = ''
  try {
    if (lines.length === 1) {
      const resp = await apiClient.search(activeBaseUrl.value, {
        q: lines[0],
        limit: searchLimit.value,
        category: searchCategory.value,
      })
      searchResults.value = resp.results
    } else {
      // Multi-query expansion merge (mirrors scripts/ams_client.py)
      const responses = await Promise.all(
        lines.map((q) =>
          apiClient.search(activeBaseUrl.value, {
            q,
            limit: searchLimit.value,
            category: searchCategory.value,
          }),
        ),
      )
      const byId = new Map()
      responses.forEach((resp, idx) => {
        for (const item of resp.results || []) {
          if (!byId.has(item.ticket_id)) {
            byId.set(item.ticket_id, {
              ...item,
              hitCount: 1,
              aggScore: item.score,
              matchedQueries: [lines[idx]],
            })
          } else {
            const cur = byId.get(item.ticket_id)
            cur.hitCount += 1
            cur.aggScore = Number((cur.aggScore + item.score).toFixed(6))
            cur.matchedQueries.push(lines[idx])
          }
        }
      })
      searchResults.value = Array.from(byId.values())
        .sort((a, b) => b.hitCount - a.hitCount || b.aggScore - a.aggScore)
        .slice(0, searchLimit.value)
        .map((x) => ({ ...x, score: x.aggScore }))
    }
  } catch (err) {
    searchError.value = err.message || String(err)
  } finally {
    searchLoading.value = false
  }
}

async function inspectTicket(ticketId) {
  modalError.value = ''
  try {
    modalTicket.value = await apiClient.ticketDetail(activeBaseUrl.value, ticketId)
  } catch (err) {
    modalError.value = err.message || String(err)
  }
}

async function inspectCategory(catId) {
  try {
    selectedCategoryDetail.value = await apiClient.categoryDetail(activeBaseUrl.value, catId)
  } catch {
    // ignore
  }
}

function searchInCategory(catId) {
  searchCategory.value = catId
  activeTab.value = 'search'
}

onMounted(() => {
  loadInitialData()
})
</script>

<template>
  <div class="app-root">
    <a class="skip-link" href="#main-content">Skip to content</a>

    <!-- Top Bar -->
    <header class="topbar">
      <div class="brand">
        <svg class="brand-mark" viewBox="0 0 32 32" fill="none" aria-hidden="true">
          <path
            d="M3 12.2 8.4 5.6 20.6 3v5.4l-9.4 2.2L9.4 22.4 3 20.6zM29 6v20l-7.6 3-9.6-3.3V28l-4-1.8 .2-5.6L12 23l-.2-12 17-5z"
            fill="currentColor"
          />
        </svg>
        <div>
          <h1>{{ t.brandTitle }}</h1>
          <p>{{ t.brandSubtitle }}</p>
        </div>
      </div>

      <div class="topbar-controls">
        <div class="health-pill" role="status" aria-live="polite">
          <span
            class="dot"
            :class="{ ok: healthState.status === 'ok', err: healthState.status === 'error' }"
          />
          <template v-if="healthState.status === 'ok'">
            <strong>{{ t.statusOnline }}</strong>
            <span>· {{ healthState.ticket_count }} {{ t.ticketsIndexed }}</span>
            <span class="muted">({{ healthState.embedding_model }})</span>
          </template>
          <template v-else-if="healthState.status === 'checking'">
            <span>{{ t.statusChecking }}</span>
          </template>
          <template v-else>
            <strong>{{ t.statusOffline }}</strong>
          </template>
        </div>

        <form style="display: inline-flex; gap: 0.35rem" @submit.prevent="applyApiUrl">
          <input
            v-model="apiUrlInput"
            class="api-input"
            type="text"
            :aria-label="t.apiUrlLabel"
            placeholder="Proxy (/api) or http://127.0.0.1:8000"
          />
          <button type="submit" class="btn sm">{{ t.applyUrl }}</button>
        </form>

        <div class="lang-switch" role="group" aria-label="Language">
          <button type="button" :aria-pressed="lang === 'en'" @click="setLang('en')">EN</button>
          <button type="button" :aria-pressed="lang === 'vi'" @click="setLang('vi')">VI</button>
        </div>
      </div>
    </header>

    <div class="app-shell">
    <!-- Accessible Tablist -->
    <div class="tablist" role="tablist" aria-label="Workspace sections">
      <button
        id="tab-classify"
        type="button"
        role="tab"
        :aria-selected="activeTab === 'classify'"
        @click="activeTab = 'classify'"
      >
        {{ t.tabs.classify }}
      </button>
      <button
        id="tab-search"
        type="button"
        role="tab"
        :aria-selected="activeTab === 'search'"
        @click="activeTab = 'search'"
      >
        {{ t.tabs.search }}
      </button>
      <button
        id="tab-categories"
        type="button"
        role="tab"
        :aria-selected="activeTab === 'categories'"
        @click="activeTab = 'categories'"
      >
        {{ t.tabs.categories }}
      </button>
      <button
        id="tab-docs"
        type="button"
        role="tab"
        :aria-selected="activeTab === 'docs'"
        @click="activeTab = 'docs'"
      >
        {{ t.tabs.docs }}
      </button>
    </div>

    <main id="main-content">
    <!-- Panel 1: Classify -->
    <section
      role="tabpanel"
      aria-labelledby="tab-classify"
      :hidden="activeTab !== 'classify' ? 'until-found' : undefined"
      :tabindex="activeTab === 'classify' ? 0 : undefined"
    >
      <div class="panel-body">
        <div class="card">
          <h2>{{ t.classify.heading }}</h2>
          <p class="muted">{{ t.classify.subheading }}</p>

          <div class="preset-row">
            <span class="muted" style="align-self: center; font-size: 0.85rem">{{ t.classify.presetsLabel }}</span>
            <button type="button" class="btn sm" @click="applyPreset('cache')">{{ t.classify.presetCache }}</button>
            <button type="button" class="btn sm" @click="applyPreset('oak')">{{ t.classify.presetOak }}</button>
            <button type="button" class="btn sm" @click="applyPreset('saml')">{{ t.classify.presetSaml }}</button>
            <button type="button" class="btn sm" @click="applyPreset('ood')">{{ t.classify.presetOod }}</button>
          </div>

          <form @submit.prevent="runClassify">
            <div class="field">
              <label for="cls-title">{{ t.classify.titleLabel }}</label>
              <input id="cls-title" v-model="clsTitle" type="text" required />
            </div>
            <div class="field">
              <label for="cls-desc">{{ t.classify.descLabel }}</label>
              <textarea id="cls-desc" v-model="clsDesc" rows="3" required />
            </div>
            <button type="submit" class="btn primary" :disabled="clsLoading">
              {{ clsLoading ? t.classify.runningBtn : t.classify.submitBtn }}
            </button>
          </form>

          <div v-if="clsError" class="alert danger" style="margin-top: 1rem">{{ clsError }}</div>
        </div>

        <div v-if="clsResult" class="card">
          <h3>{{ t.classify.resultTitle }}</h3>

          <div v-if="clsResult.potential_duplicate" class="alert warn" style="margin-bottom: 0.85rem">
            <strong>{{ t.classify.duplicateAlert }}</strong>
            <code>{{ clsResult.duplicate_ticket_id }}</code>
            <button
              type="button"
              class="btn sm"
              style="margin-left: 0.5rem"
              @click="inspectTicket(clsResult.duplicate_ticket_id)"
            >
              {{ t.classify.inspectBtn }}
            </button>
          </div>

          <div
            class="alert"
            :class="clsResult.requires_human_review ? 'warn' : ''"
            style="margin-bottom: 1rem"
          >
            <template v-if="clsResult.requires_human_review">
              <strong>{{ t.classify.reviewAlert }}</strong>
              <span>{{ clsResult.review_reasons.join(', ') }}</span>
            </template>
            <template v-else>
              <span class="badge ok">{{ t.classify.autoRoutable }}</span>
            </template>
          </div>

          <div class="grid-3">
            <div>
              <div class="muted" style="font-size: 0.82rem">{{ t.classify.primaryCat }}</div>
              <div style="font-size: 1.15rem; font-weight: 700">{{ clsResult.category }}</div>
              <div v-if="clsResult.subcategory" class="muted" style="font-size: 0.85rem">
                {{ t.classify.subcategory }}: <code>{{ clsResult.subcategory }}</code>
              </div>
            </div>
            <div>
              <div class="muted" style="font-size: 0.82rem">{{ t.classify.suggestedSkill }}</div>
              <div style="font-size: 1.05rem; font-weight: 600">
                <code>{{ clsResult.suggested_skill }}</code>
              </div>
            </div>
            <div>
              <div class="muted" style="font-size: 0.82rem">
                {{ t.classify.confidence }}: <strong>{{ (clsResult.confidence * 100).toFixed(1) }}%</strong>
              </div>
              <div class="meter">
                <div :style="{ width: `${Math.min(100, clsResult.confidence * 100)}%` }" />
              </div>
            </div>
          </div>

          <div v-if="clsResult.alternatives?.length" style="margin-top: 1rem">
            <strong>{{ t.classify.alternatives }}:</strong>
            <div style="display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.4rem">
              <span v-for="alt in clsResult.alternatives" :key="alt.category" class="badge">
                {{ alt.category }} ({{ (alt.confidence * 100).toFixed(1) }}%)
              </span>
            </div>
          </div>

          <div v-if="clsResult.evidence?.length" style="margin-top: 1.2rem">
            <h4 style="margin: 0 0 0.5rem">{{ t.classify.evidenceTitle }}</h4>
            <div class="table-wrapper" tabindex="0" role="region" aria-label="Evidence tickets">
              <table>
                <thead>
                  <tr>
                    <th>{{ t.search.colId }}</th>
                    <th>{{ t.search.colTitle }}</th>
                    <th>{{ t.search.colCategory }}</th>
                    <th>Similarity</th>
                    <th>{{ t.search.colAction }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="ev in clsResult.evidence" :key="ev.ticket_id">
                    <th><code>{{ ev.ticket_id }}</code></th>
                    <td :data-label="t.search.colTitle">{{ ev.title }}</td>
                    <td :data-label="t.search.colCategory"><span class="badge">{{ ev.category }}</span></td>
                    <td data-label="Similarity">{{ (ev.similarity * 100).toFixed(1) }}%</td>
                    <td :data-label="t.search.colAction">
                      <button type="button" class="btn sm" @click="inspectTicket(ev.ticket_id)">
                        {{ t.classify.inspectBtn }}
                      </button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- Panel 2: Hybrid Search -->
    <section
      role="tabpanel"
      aria-labelledby="tab-search"
      :hidden="activeTab !== 'search' ? 'until-found' : undefined"
      :tabindex="activeTab === 'search' ? 0 : undefined"
    >
      <div class="panel-body">
        <div class="card">
          <h2>{{ t.search.heading }}</h2>
          <p class="muted">{{ t.search.subheading }}</p>

          <form @submit.prevent="runSearch">
            <div class="field">
              <label for="search-q">{{ t.search.queryLabel }}</label>
              <textarea
                id="search-q"
                v-model="searchQueryText"
                rows="3"
                :placeholder="t.search.queryPlaceholder"
                required
              />
              <small class="muted">{{ t.search.multiQueryHint }}</small>
            </div>

            <div class="grid-2">
              <div class="field">
                <label for="search-cat">{{ t.search.categoryFilter }}</label>
                <select id="search-cat" v-model="searchCategory">
                  <option value="">{{ t.search.allCategories }}</option>
                  <option v-for="c in categories" :key="c.id" :value="c.id">
                    {{ c.name }} ({{ c.ticket_count }})
                  </option>
                </select>
              </div>
              <div class="field">
                <label for="search-limit">{{ t.search.limitLabel }}</label>
                <input id="search-limit" v-model.number="searchLimit" type="number" min="1" max="50" />
              </div>
            </div>

            <button type="submit" class="btn primary" :disabled="searchLoading">
              {{ searchLoading ? t.search.searchingBtn : t.search.searchBtn }}
            </button>
          </form>

          <div v-if="searchError" class="alert danger" style="margin-top: 1rem">{{ searchError }}</div>
        </div>

        <div class="card">
          <p v-if="searchResults.length === 0" class="muted" style="margin: 0">
            {{ t.search.noResults }}
          </p>
          <div
            v-else
            class="table-wrapper"
            tabindex="0"
            role="region"
            aria-labelledby="search-results-caption"
          >
            <table>
              <caption id="search-results-caption" style="text-align: left; padding: 0.5rem 0.75rem; font-weight: 600">
                {{ searchResults.length }} results
              </caption>
              <thead>
                <tr>
                  <th>{{ t.search.colId }}</th>
                  <th>{{ t.search.colTitle }}</th>
                  <th>{{ t.search.colCategory }}</th>
                  <th>{{ t.search.colScore }}</th>
                  <th>{{ t.search.colRootCause }}</th>
                  <th>{{ t.search.colAction }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in searchResults" :key="item.ticket_id">
                  <th><code>{{ item.ticket_id }}</code></th>
                  <td :data-label="t.search.colTitle">{{ item.title }}</td>
                  <td :data-label="t.search.colCategory"><span class="badge">{{ item.category }}</span></td>
                  <td data-label="Score">{{ item.score.toFixed(4) }}</td>
                  <td :data-label="t.search.colRootCause">{{ item.root_cause }}</td>
                  <td :data-label="t.search.colAction">
                    <button type="button" class="btn sm" @click="inspectTicket(item.ticket_id)">
                      {{ t.classify.inspectBtn }}
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </section>

    <!-- Panel 3: Categories -->
    <section
      role="tabpanel"
      aria-labelledby="tab-categories"
      :hidden="activeTab !== 'categories' ? 'until-found' : undefined"
      :tabindex="activeTab === 'categories' ? 0 : undefined"
    >
      <div class="panel-body">
        <div class="card">
          <h2>{{ t.categories.heading }}</h2>
          <p class="muted">{{ t.categories.subheading }}</p>
          <div class="grid-3">
            <button
              v-for="cat in categories"
              :key="cat.id"
              type="button"
              class="card"
              style="text-align: left; cursor: pointer"
              @click="inspectCategory(cat.id)"
            >
              <div style="display: flex; justify-content: space-between; align-items: center">
                <strong>{{ cat.name }}</strong>
                <span class="badge">{{ cat.ticket_count }}</span>
              </div>
              <p class="muted" style="font-size: 0.85rem; margin: 0.4rem 0 0">{{ cat.description }}</p>
            </button>
          </div>
        </div>

        <div v-if="selectedCategoryDetail" class="card">
          <div style="display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.75rem; align-items: center">
            <div>
              <h3 style="margin: 0">{{ selectedCategoryDetail.name }} (<code>{{ selectedCategoryDetail.id }}</code>)</h3>
              <p class="muted" style="margin: 0.25rem 0 0">{{ selectedCategoryDetail.description }}</p>
            </div>
            <button type="button" class="btn primary sm" @click="searchInCategory(selectedCategoryDetail.id)">
              {{ t.categories.searchThisCat }}
            </button>
          </div>

          <div style="margin-top: 1rem">
            <strong>{{ t.categories.suggestedSkill }}:</strong>
            <code style="margin-left: 0.4rem">{{ selectedCategoryDetail.suggested_skill }}</code>
          </div>

          <div style="margin-top: 0.85rem">
            <strong>{{ t.categories.subcategories }}:</strong>
            <div style="display: flex; flex-wrap: wrap; gap: 0.4rem; margin-top: 0.35rem">
              <span v-for="sub in selectedCategoryDetail.subcategories" :key="sub" class="badge">
                {{ sub }}
              </span>
            </div>
          </div>

          <div style="margin-top: 0.85rem">
            <strong>{{ t.categories.keywords }}:</strong>
            <div style="display: flex; flex-wrap: wrap; gap: 0.4rem; margin-top: 0.35rem">
              <code v-for="kw in selectedCategoryDetail.keywords" :key="kw" class="badge">{{ kw }}</code>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- Panel 4: Docs & MCP Architecture -->
    <section
      role="tabpanel"
      aria-labelledby="tab-docs"
      :hidden="activeTab !== 'docs' ? 'until-found' : undefined"
      :tabindex="activeTab === 'docs' ? 0 : undefined"
    >
      <DocsSection :lang="lang" :t="t" />
    </section>

    </main>

    <!-- Native Modal Dialog -->
    <TicketModal :ticket="modalTicket" :t="t" @close="modalTicket = null" />
    </div>
  </div>
</template>
