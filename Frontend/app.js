// app.js

const API_BASE = "http://localhost:8000";
let currentUserId = "11111111-1111-1111-1111-111111111111";
let currentOffset = 0, isLoading = false, hasMore = true;
let currentSearchQuery = "", currentSearchTag = "";
let observer = null;

// --- Utility Functions ---
async function fetchAPI(url, options = {}) {
    const res = await fetch(url, options);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
}

function debounce(func, timeout = 400){
    let timer;
    return (...args) => { clearTimeout(timer); timer = setTimeout(() => { func.apply(this, args); }, timeout); };
}

// --- Navigation & Routing ---
function switchTab(tabName) {
    document.querySelectorAll('.nav-btn, .mob-btn').forEach(btn => {
        btn.classList.remove('active');
        if(btn.dataset.tab === tabName) btn.classList.add('active');
    });
    
    closeDetailView(); // Always close detail view when switching tabs
    
    if (tabName === 'feed') showFeed();
    else if (tabName === 'saved') showSaved();
    else if (tabName === 'notifications') document.getElementById('mainView').innerHTML = '<div class="section-title" style="margin-top:20px;">🔔 Alerts</div><div class="status-msg">Notifications system active.</div>';
    else if (tabName === 'profile') document.getElementById('mainView').innerHTML = '<div class="section-title" style="margin-top:20px;">👤 Profile</div><div class="status-msg">Profile updater active.</div>';
    
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

document.querySelectorAll('.nav-btn, .mob-btn').forEach(btn => {
    btn.addEventListener('click', () => switchTab(btn.dataset.tab));
});

document.getElementById('loadUserBtn').onclick = () => {
    currentUserId = document.getElementById('userIdInput').value;
    switchTab('feed');
};

// --- Chatbot Logic ---
const chatWindow = document.getElementById('chatWindow');
const chatBody = document.getElementById('chatBody');
const chatInput = document.getElementById('chatInput');

document.getElementById('chatBtn').onclick = () => chatWindow.style.display = 'flex';
document.getElementById('chatClose').onclick = () => chatWindow.style.display = 'none';

async function sendChatMessage() {
    const msg = chatInput.value.trim();
    if (!msg) return;
    
    chatBody.insertAdjacentHTML('beforeend', `<div class="chat-msg user">${escapeHtml(msg)}</div>`);
    chatInput.value = '';
    chatBody.scrollTop = chatBody.scrollHeight;
    
    const loadingId = 'loading-' + Date.now();
    chatBody.insertAdjacentHTML('beforeend', `<div class="chat-msg ai" id="${loadingId}">Thinking...</div>`);
    chatBody.scrollTop = chatBody.scrollHeight;
    
    try {
        const data = await fetchAPI(`${API_BASE}/chat`, {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ user_id: currentUserId, message: msg })
        });
        document.getElementById(loadingId).innerText = data.reply;
    } catch (err) {
        document.getElementById(loadingId).innerText = "Sorry, I couldn't reach the server.";
    }
    chatBody.scrollTop = chatBody.scrollHeight;
}

document.getElementById('chatSendBtn').onclick = sendChatMessage;
chatInput.onkeypress = (e) => { if (e.key === 'Enter') sendChatMessage(); };

// --- Feed & Semantic Search ---
async function showFeed() {
    const mainView = document.getElementById('mainView');
    mainView.innerHTML = `
        <div class="hero">
            <div class="hero-watermark">🇮🇳</div>
            <div class="hero-content">
                <h1>SchemeMedia</h1>
                <p class="sub-hi">सरकारी योजनाओं का सोशल प्लेटफॉर्म</p>
                <p class="sub-en">Discover 1000+ government schemes tailored for you</p>
                <div class="hero-btns">
                    <button class="btn-white" onclick="document.getElementById('feedContainer').scrollIntoView({behavior:'smooth'})">Explore Feed ➔</button>
                    <button class="btn-outline" onclick="document.getElementById('searchInput').focus()">🔍 Search</button>
                    <button class="btn-outline" onclick="document.getElementById('chatWindow').style.display='flex'">💬 Ask AI</button>
                </div>
            </div>
        </div>
        
        <div class="section-title">Browse by Category</div>
        <div class="category-grid" id="categoryGrid"></div>
        
        <div class="section-title">🔍 Semantic Search</div>
        <div class="search-bar">
            <input type="text" id="searchInput" placeholder="Describe what you need (e.g., 'Help for pregnant women')...">
            <button id="searchBtn" style="background:#ea580c; color:white; border:none; padding:0 24px; border-radius:16px; font-weight:700; cursor:pointer; box-shadow: 0 2px 4px rgba(0,0,0,0.05);">Search</button>
        </div>
        
        <div class="section-title" id="feedTitle">📈 Trending Schemes</div>
        <div class="feed" id="feedContainer"></div>
        <div id="loadingSentinel" class="status-msg"></div>
    `;
    
    const categories = [
        { id: 'agriculture', icon: '🌾', label: 'Agriculture' },
        { id: 'education', icon: '📚', label: 'Education' },
        { id: 'health', icon: '❤️', label: 'Health' },
        { id: 'housing', icon: '🏠', label: 'Housing' },
        { id: 'finance', icon: '💰', label: 'Finance' },
        { id: 'women', icon: '👩‍👧', label: 'Women & Child' },
        { id: 'skill', icon: '🔧', label: 'Skill Dev' },
        { id: 'rural', icon: '🌿', label: 'Rural Dev' },
        { id: 'sports', icon: '🏏', label: 'Sports' }
    ];
    
    const catGrid = document.getElementById('categoryGrid');
    categories.forEach(cat => {
        catGrid.insertAdjacentHTML('beforeend', `
            <div class="cat-card" onclick="triggerCategorySearch('${cat.id}', '${cat.label}')">
                <div class="cat-emoji">${cat.icon}</div>
                <div class="cat-text">${cat.label}</div>
            </div>
        `);
    });
    
    // Attach Semantic Search Event Listeners
    document.getElementById('searchBtn').addEventListener('click', runSearch);
    document.getElementById('searchInput').addEventListener('input', debounce(runSearch, 600)); // 600ms wait for AI search
    document.getElementById('searchInput').addEventListener('keypress', (e) => {
        if (e.key === 'Enter') runSearch();
    });
    
    currentSearchQuery = ""; currentSearchTag = ""; currentOffset = 0; hasMore = true;
    setupObserver();
    await loadNextBatch();
}

window.triggerCategorySearch = function(tagId, label) {
    currentSearchTag = tagId; currentSearchQuery = "";
    document.getElementById('searchInput').value = "";
    document.getElementById('feedTitle').innerText = `📑 Schemes for: ${label}`;
    document.getElementById('feedContainer').scrollIntoView({behavior:'smooth'});
    currentOffset = 0; hasMore = true; document.getElementById('feedContainer').innerHTML = '';
    loadNextBatch();
}

async function runSearch() {
    currentSearchQuery = document.getElementById('searchInput').value.trim();
    // Don't clear currentSearchTag here, so users can filter by category AND type a search query!
    
    document.getElementById('feedTitle').innerText = currentSearchQuery ? `🔍 AI Search Results` : `📈 Trending Schemes`;
    currentOffset = 0; hasMore = true; document.getElementById('feedContainer').innerHTML = '';
    await loadNextBatch();
}

function setupObserver() {
    if (observer) observer.disconnect();
    observer = new IntersectionObserver(entries => {
        if (entries[0].isIntersecting && !isLoading && hasMore) loadNextBatch();
    }, { rootMargin: '300px' });
    observer.observe(document.getElementById('loadingSentinel'));
}

async function loadNextBatch() {
    if (isLoading || !hasMore) return;
    isLoading = true;
    const sentinel = document.getElementById('loadingSentinel');
    const feedContainer = document.getElementById('feedContainer');
    sentinel.innerHTML = '<div class="spinner"></div>';
    
    let endpoint = (currentSearchQuery || currentSearchTag) 
        ? `${API_BASE}/schemes/search?q=${encodeURIComponent(currentSearchQuery)}&tag=${encodeURIComponent(currentSearchTag)}&limit=10&offset=${currentOffset}`
        : `${API_BASE}/recommendations/${currentUserId}?limit=10&offset=${currentOffset}`;
        
    try {
        const schemes = await fetchAPI(endpoint);
        if (!schemes.length && currentOffset === 0) {
            sentinel.innerHTML = "No schemes found matching criteria."; hasMore = false; isLoading = false; return;
        }
        schemes.forEach(scheme => {
            feedContainer.insertAdjacentHTML('beforeend', generateSchemeCardHTML(scheme));
        });
        currentOffset += schemes.length;
        if (schemes.length < 10) { hasMore = false; sentinel.innerHTML = "✨ End of results"; }
        else { sentinel.innerHTML = ""; }
    } catch (err) {
        sentinel.innerHTML = `<div class="status-msg">Failed to load. Is backend running?</div>`; hasMore = false;
    } finally { isLoading = false; }
}

// --- Detail View Logic ---
window.closeDetailView = function() {
    document.getElementById('detailView').style.display = 'none';
    document.getElementById('mainView').style.display = 'block';
};

window.postDetailComment = async function(schemeId) {
    const input = document.getElementById('detailCommentInput');
    const content = input.value.trim();
    if (!content) return;
    
    const btn = document.querySelector('.comment-post-btn');
    btn.innerText = "Posting..."; btn.disabled = true;
    try {
        await fetchAPI(`${API_BASE}/comment`, {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ user_id: currentUserId, scheme_id: schemeId, content })
        });
        input.value = '';
        
        const list = document.getElementById('detailCommentList');
        const newHtml = `
            <div class="comment-bubble">
                <div class="comment-author">You <span style="color:#9ca3af; font-weight:400; font-size:11px; margin-left:8px;">Just now</span></div>
                <div class="comment-text">${escapeHtml(content)}</div>
            </div>
        `;
        if (list.innerHTML.includes("No comments yet")) list.innerHTML = newHtml;
        else list.insertAdjacentHTML('afterbegin', newHtml);
        
    } catch (err) { alert("Comment failed."); } 
    finally { btn.innerText = "Post Comment"; btn.disabled = false; }
};

// --- Event Delegation (Likes, Saves, Explore) ---
document.getElementById('content').addEventListener('click', async (e) => {
    const card = e.target.closest('.card, .similar-card');
    if (!card) return;
    const schemeId = card.dataset.schemeId;
    
    // Like Action
    if (e.target.closest('.like-btn')) {
        e.stopPropagation();
        const btn = e.target.closest('.like-btn');
        if (btn.disabled) return;
        const countSpan = btn.querySelector('.like-count');
        let current = parseInt(countSpan.innerText);
        btn.classList.add('liked'); btn.disabled = true; countSpan.innerText = current + 1;
        try {
            await fetchAPI(`${API_BASE}/like`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ user_id: currentUserId, scheme_id: schemeId }) });
        } catch (err) { countSpan.innerText = current; btn.classList.remove('liked'); btn.disabled = false; }
        return;
    }
    
    // Save Action
    if (e.target.closest('.save-btn')) {
        e.stopPropagation();
        const btn = e.target.closest('.save-btn');
        if (btn.disabled) return;
        btn.innerText = "⏳ Saving...";
        try {
            await fetchAPI(`${API_BASE}/save`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ user_id: currentUserId, scheme_id: schemeId }) });
            btn.innerText = "✅ Saved"; btn.disabled = true;
        } catch (err) { btn.innerText = "🔖 Save"; }
        return;
    }
    
    // Explore / View Details Full Page Transition
    if (e.target.classList.contains('explore-btn') || e.target.closest('.view-btn') || e.target.closest('.similar-card')) {
        let sid = schemeId;
        if (e.target.closest('.similar-card')) sid = e.target.closest('.similar-card').dataset.schemeId;
        if (!sid) return;

        const mainView = document.getElementById('mainView');
        const detailView = document.getElementById('detailView');
        
        mainView.style.display = 'none';
        detailView.style.display = 'block';
        detailView.innerHTML = '<div class="spinner" style="margin: 100px auto;"></div>';
        window.scrollTo(0,0);
        
        try {
            const [details, similarSchemes] = await Promise.all([
                fetchAPI(`${API_BASE}/scheme/${sid}`),
                fetchAPI(`${API_BASE}/scheme/${sid}/similar`)
            ]);
            detailView.innerHTML = generateSchemeDetailHTML(details, similarSchemes);
            
            // Attach Star Rating Logic
            const starContainer = document.getElementById('starRatingContainer');
            if (starContainer) {
                starContainer.addEventListener('click', async (starEvent) => {
                    if(starEvent.target.classList.contains('star-btn')) {
                        const val = parseInt(starEvent.target.dataset.val);
                        Array.from(starContainer.children).forEach(s => {
                            if(parseInt(s.dataset.val) <= val) s.classList.add('active');
                            else s.classList.remove('active');
                        });
                        try {
                            await fetchAPI(`${API_BASE}/rate`, {
                                method: 'POST', headers: { 'Content-Type': 'application/json' },
                                body: JSON.stringify({ user_id: currentUserId, scheme_id: sid, rating: val })
                            });
                        } catch(err) { console.error("Rating failed"); }
                    }
                });
            }
        } catch (err) { detailView.innerHTML = `<button class="back-btn" onclick="closeDetailView()">← Back</button><div class="status-msg">Failed to load scheme details.</div>`; }
    }
});

// --- Saved Tab ---
async function showSaved() {
    const mainView = document.getElementById('mainView');
    mainView.innerHTML = '<div class="section-title" style="margin-top:20px;">🔖 Saved Schemes</div><div id="feedContainer" class="feed"></div><div id="loadingSentinel" class="spinner"></div>';
    try {
        const schemes = await fetchAPI(`${API_BASE}/user/${currentUserId}/saved`);
        document.getElementById('loadingSentinel').style.display = 'none';
        if (!schemes.length) { document.getElementById('feedContainer').innerHTML = '<div class="status-msg">No saved schemes yet.</div>'; return; }
        document.getElementById('feedContainer').innerHTML = schemes.map(scheme => generateSchemeCardHTML(scheme)).join('');
        document.querySelectorAll('.save-btn').forEach(btn => { btn.innerText = "✅ Saved"; btn.disabled = true; });
    } catch (err) { document.getElementById('loadingSentinel').outerHTML = '<div class="status-msg">Error loading saved schemes.</div>'; }
}

// Initial Load
showFeed();