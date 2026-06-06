/** 灵枢 - 前端公共脚本（认证、导航、工具函数） */
const LING_SHU_BASE = '/api/v1';

function getToken() {
  return localStorage.getItem('ling-shu-token') || sessionStorage.getItem('ling-shu-token');
}

function getCachedUser() {
  try { return JSON.parse(localStorage.getItem('ling-shu-user') || sessionStorage.getItem('ling-shu-user')); } catch(e) { return null; }
}

function authHeaders() {
  return {
    'Authorization': 'Bearer ' + getToken(),
    'Content-Type': 'application/json',
  };
}

function toast(msg, type) {
  var el = document.getElementById('toast');
  if (!el) return;
  el.textContent = msg;
  el.className = 'toast toast-' + (type || 'success');
  setTimeout(function () { el.classList.add('show'); }, 10);
  setTimeout(function () { el.classList.remove('show'); }, 2500);
}

function esc(s) {
  var d = document.createElement('div');
  d.textContent = s;
  return d.innerHTML;
}

/** 根据角色渲染导航栏 */
function renderNav(active) {
  var user = getCachedUser();
  if (!user) return;
  var roleNavs = {
    user: [
      { href: '/chat', icon: '💬', label: '智能客服' },
    ],
    agent: [
      { href: '/agent', icon: '📋', label: '工单管理' },
      { href: '/chat', icon: '🤖', label: 'AI 辅助' },
    ],
    admin: [
      { href: '/admin', icon: '📊', label: '总览' },
      { href: '/agent', icon: '📋', label: '工单' },
      { href: '/chat', icon: '🤖', label: 'AI' },
    ],
  };
  var navs = roleNavs[user.role] || roleNavs.user;
  var nav = document.getElementById('topnav');
  if (!nav) return;
  var html = '<span class="topnav-logo">🫀 灵枢 <span>V4</span></span>';
  for (var i = 0; i < navs.length; i++) {
    var n = navs[i];
    var cls = n.href === active ? ' class="active"' : '';
    html += '<a href="' + n.href + '"' + cls + '>' + n.icon + ' ' + n.label + '</a>';
  }
  html += '<span class="topnav-badge">智能客服平台</span>';
  html += '<span style="margin-left:auto;font-size:12px;display:flex;align-items:center;gap:10px;">';
  html += '<span id="navUser" style="color:var(--text-muted);"></span>';
  html += '<span id="navRole" style="font-size:11px;padding:2px 8px;border-radius:8px;background:var(--bg);color:var(--text-muted);"></span>';
  html += '<button onclick="logout()" style="background:none;border:1px solid var(--border);border-radius:6px;padding:4px 10px;font-size:12px;cursor:pointer;color:var(--text-muted);transition:var(--transition);">退出</button>';
  html += '</span>';
  nav.innerHTML = html;
  applyNavUser(user);
}

function logout() {
  localStorage.removeItem('ling-shu-token');
  localStorage.removeItem('ling-shu-user');
  sessionStorage.removeItem('ling-shu-token');
  sessionStorage.removeItem('ling-shu-user');
  window.location.href = '/login';
}

function hasRole(user, minRole) {
  var levels = { user: 1, agent: 2, admin: 3 };
  return (levels[user.role] || 0) >= (levels[minRole] || 1);
}

function applyNavUser(user) {
  var nu = document.getElementById('navUser');
  if (nu) nu.textContent = user.username;
  var nr = document.getElementById('navRole');
  if (nr) nr.textContent = user.role === 'admin' ? '管理员' : (user.role === 'agent' ? '客服' : '用户');
}

async function checkAuth(options) {
  options = options || {};
  var token = getToken();
  if (!token) {
    window.location.href = '/login';
    return null;
  }
  try {
    var r = await fetch('/api/v1/auth/me', {
      headers: { 'Authorization': 'Bearer ' + token },
    });
    if (!r.ok) throw new Error();
    var user = await r.json();
    applyNavUser(user);
    // 缓存用户角色信息
    var storage = localStorage.getItem('ling-shu-token') ? localStorage : sessionStorage;
    storage.setItem('ling-shu-user', JSON.stringify(user));
    // 根路径按角色跳转
    if (window.location.pathname === '/') {
      var roleHome = { user: '/chat', agent: '/agent', admin: '/admin' };
      window.location.href = roleHome[user.role] || '/chat';
      return null;
    }
    if (options.onUser) options.onUser(user);
    return user;
  } catch (e) {
    window.location.href = '/login';
    return null;
  }
}

document.addEventListener('DOMContentLoaded', function() {
  var nav = document.getElementById('topnav');
  if (nav) {
    var path = window.location.pathname;
    var user = getCachedUser();
    if (user) renderNav(path);
  }
});
