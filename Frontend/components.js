// components.js

function escapeHtml(str) {
    if (!str) return '';
    return String(str).replace(/[&<>]/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[m]);
}

function getCategoryStyles(category) {
    const cat = (category || '').toLowerCase();
    if (cat.includes('health')) return 'bg: #fee2e2; color: #b91c1c;';
    if (cat.includes('edu')) return 'bg: #dbeafe; color: #1d4ed8;';
    if (cat.includes('agri')) return 'bg: #dcfce7; color: #15803d;';
    if (cat.includes('house')) return 'bg: #fef08a; color: #a16207;';
    return 'bg: #f3f4f6; color: #4b5563;';
}

function generateSchemeCardHTML(s) {
    const catStyle = getCategoryStyles(s.category);
    const bgMatch = catStyle.match(/bg: ([^;]+);/);
    const colMatch = catStyle.match(/color: ([^;]+);/);
    const bgColor = bgMatch ? bgMatch[1] : '#f3f4f6';
    const color = colMatch ? colMatch[1] : '#4b5563';
    
    const words = s.name.split(' ').filter(w => w.length > 4).slice(0, 3);
    const tagsHtml = words.map(w => `<span class="hash-tag">#${w.toLowerCase()}</span>`).join('');

    return `
        <div class="card explore-btn" data-scheme-id="${s.scheme_id}">
            <div class="card-meta">
                <div class="card-tags">
                    <span class="tag-main" style="background:${bgColor}; color:${color};">${escapeHtml(s.category || 'General')}</span>
                    <span class="tag-sub">${escapeHtml(s.jurisdiction || 'Central')}</span>
                </div>
                <span class="scheme-type">${escapeHtml(s.scheme_type || 'Policy')}</span>
            </div>
            <h3>${escapeHtml(s.name)}</h3>
            <div class="dept">Government Scheme</div>
            <p class="desc">${escapeHtml(s.description_short)}</p>
            <div class="hash-tags">${tagsHtml}</div>
            
            <div class="card-actions">
                <button class="act-btn like-btn">❤️ <span class="like-count">${s.like_count || 0}</span></button>
                <button class="act-btn save-btn">🔖 Save</button>
                <div class="view-btn">View Details ➔</div>
            </div>
        </div>
    `;
}

function generateSchemeDetailHTML(details, similarSchemes) {
    const tagsHtml = details.tags && details.tags.length > 0 
        ? details.tags.map(t => `<span class="d-tag-blue">#${escapeHtml(t)}</span>`).join('') 
        : '';

    let benefitsHtml = '<p style="font-size:13px; color:#6b7280;">No specific monetary benefits listed.</p>';
    if (details.eligibility_json?.benefits?.length > 0) {
        benefitsHtml = details.eligibility_json.benefits.map(b => `
            <div class="benefit-box">
                <div class="benefit-stage">${escapeHtml(b.stage)}</div>
                <div class="benefit-amount">${escapeHtml(String(b.amount))}</div>
            </div>`).join('');
    }

    let docsHtml = '<p style="font-size:13px; color:#6b7280;">No documents specified.</p>';
    if (details.eligibility_json?.documents_required?.length > 0) {
        docsHtml = details.eligibility_json.documents_required.map(d => `
            <div class="doc-item">
                <span class="doc-bullet">•</span>
                <span>${escapeHtml(d)}</span>
            </div>`).join('');
    }

    let similarHtml = '<div style="font-size:13px; color:#6b7280;">No similar schemes found.</div>';
    if (similarSchemes && similarSchemes.length > 0) {
        similarHtml = similarSchemes.map(sim => `
            <div class="info-card explore-btn" data-scheme-id="${sim.scheme_id}" style="cursor: pointer; padding: 16px;">
                <div style="display:flex; gap:6px; margin-bottom:8px;">
                    <span class="d-tag-red" style="font-size:10px; padding: 2px 8px;">${escapeHtml(sim.category || 'General')}</span>
                </div>
                <h3 style="font-size:14px; font-weight:700; color:#111827; margin-bottom:4px;">${escapeHtml(sim.name)}</h3>
                <p style="font-size:12px; color:#6b7280; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden;">${escapeHtml(sim.description_short)}</p>
            </div>
        `).join('');
    }

    let commentsHtml = '<div style="font-size:13px; color:#6b7280;">No comments yet. Be the first!</div>';
    if (details.comments && details.comments.length > 0) {
        commentsHtml = details.comments.map(c => `
            <div class="comment-bubble">
                <div class="comment-author">${escapeHtml(c.full_name || 'Anonymous User')} <span style="color:#9ca3af; font-weight:400; font-size:11px; margin-left:8px;">${new Date(c.created_at).toLocaleDateString()}</span></div>
                <div class="comment-text">${escapeHtml(c.content)}</div>
            </div>
        `).join('');
    }

    return `
        <button class="back-btn" onclick="closeDetailView()">← Back to Schemes</button>
        
        <div class="detail-grid">
            <div class="detail-main">
                <div class="info-card">
                    <div class="detail-tags">
                        <span class="d-tag-red">${escapeHtml(details.category || 'General Welfare')}</span>
                        <span class="d-tag-blue">${escapeHtml(details.jurisdiction || 'Central')}</span>
                        <span class="d-tag-purple">${escapeHtml(details.scheme_type || 'Policy')}</span>
                    </div>
                    <h1 class="detail-title">${escapeHtml(details.name)}</h1>
                    <div class="detail-dept">Government Scheme Information</div>
                    <p class="detail-desc">${escapeHtml(details.description_short)}</p>
                    
                    <div class="detail-stats">
                        <div class="stat-item">❤️ ${details.like_count || 0} Likes</div>
                        <div class="stat-item">⭐ ${details.avg_rating || 0} Rating</div>
                        <div class="stat-item">💬 ${details.comments?.length || 0} Comments</div>
                    </div>
                </div>

                <div class="info-card">
                    <div class="info-card-header">💰 Benefits</div>
                    ${benefitsHtml}
                </div>

                <div class="info-card">
                    <div class="info-card-header">📄 Required Documents</div>
                    ${docsHtml}
                </div>

                <div class="info-card">
                    <div class="info-card-header">⭐ Rate this Scheme</div>
                    <div class="star-rating" id="starRatingContainer" data-scheme-id="${details.scheme_id}">
                        <button class="star-btn" data-val="1">★</button>
                        <button class="star-btn" data-val="2">★</button>
                        <button class="star-btn" data-val="3">★</button>
                        <button class="star-btn" data-val="4">★</button>
                        <button class="star-btn" data-val="5">★</button>
                    </div>
                </div>

                <div class="info-card">
                    <div class="info-card-header">💬 Comments (${details.comments?.length || 0})</div>
                    <div>
                        <textarea id="detailCommentInput" class="comment-textarea" placeholder="Share your experience or questions..."></textarea>
                        <button class="comment-post-btn" onclick="postDetailComment('${details.scheme_id}')">Post Comment</button>
                    </div>
                    <div class="comment-list" id="detailCommentList">
                        ${commentsHtml}
                    </div>
                </div>
            </div>

            <div class="detail-sidebar">
                <h3 style="font-size: 15px; font-weight: 700; color: #1f2937; margin-bottom: 16px;">✨ Similar Schemes</h3>
                <div class="similar-schemes-container">
                    ${similarHtml}
                </div>
            </div>
        </div>
    `;
}