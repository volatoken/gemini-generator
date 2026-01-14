import React, { useState, useEffect, useCallback } from 'react';
import {
    Sparkles, Users, FileText, Image, Play, Pause, RefreshCw, Plus, Trash2,
    Upload, Search, Clock, CheckCircle, XCircle, Loader2, Eye, Download, X, Shuffle
} from 'lucide-react';

// API helpers
const api = {
    get: async (url) => {
        const res = await fetch(url);
        return res.json();
    },
    post: async (url, data) => {
        const res = await fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        return res.json();
    },
    delete: async (url) => {
        const res = await fetch(url, { method: 'DELETE' });
        return res.json();
    }
};

// Status Badge
const StatusBadge = ({ status }) => {
    const styles = {
        active: 'bg-green-500/20 text-green-400 border-green-500/30',
        rate_limited: 'bg-yellow-500/20 text-yellow-400 border-yellow-500/30',
        needs_login: 'bg-blue-500/20 text-blue-400 border-blue-500/30',
        error: 'bg-red-500/20 text-red-400 border-red-500/30',
        pending: 'bg-yellow-500/20 text-yellow-400 border-yellow-500/30',
        processing: 'bg-blue-500/20 text-blue-400 border-blue-500/30',
        completed: 'bg-green-500/20 text-green-400 border-green-500/30',
        failed: 'bg-red-500/20 text-red-400 border-red-500/30',
    };
    return (
        <span className={`px-2 py-0.5 rounded-full text-xs border ${styles[status] || styles.error}`}>
            {status?.replace('_', ' ')}
        </span>
    );
};

// Tab Button
const TabButton = ({ icon: Icon, label, isActive, onClick }) => (
    <button onClick={onClick} className={`flex items-center gap-2 px-4 py-2 rounded-lg transition-all ${isActive ? 'bg-blue-500/20 text-white border border-blue-500/30' : 'text-gray-400 hover:text-white hover:bg-gray-800'
        }`}>
        <Icon size={18} />
        <span className="font-medium">{label}</span>
    </button>
);

// Account Panel
const AccountPanel = () => {
    const [accounts, setAccounts] = useState([]);
    const [stats, setStats] = useState(null);
    const [loading, setLoading] = useState(true);
    const [showAdd, setShowAdd] = useState(false);
    const [email, setEmail] = useState('');

    const fetchAccounts = useCallback(async () => {
        const data = await api.get('/api/accounts');
        setAccounts(data.accounts || []);
        setStats(data.stats || null);
        setLoading(false);
    }, []);

    useEffect(() => { fetchAccounts(); const i = setInterval(fetchAccounts, 30000); return () => clearInterval(i); }, [fetchAccounts]);

    const handleAdd = async (e) => {
        e.preventDefault();
        if (!email.trim()) return;
        await api.post('/api/accounts', { email: email.trim() });
        setEmail(''); setShowAdd(false); fetchAccounts();
    };

    const handleDelete = async (id) => {
        if (!confirm('Delete this account?')) return;
        await api.delete(`/api/accounts/${id}`);
        fetchAccounts();
    };

    if (loading) return <div className="flex justify-center py-20"><Loader2 className="animate-spin text-blue-500" size={32} /></div>;

    return (
        <div className="p-6">
            <div className="flex justify-between items-center mb-6">
                <div>
                    <h2 className="text-2xl font-bold text-white">Gemini Accounts</h2>
                    <p className="text-gray-400 text-sm">Manage your Gemini Student Pro accounts</p>
                </div>
                <button onClick={() => setShowAdd(true)} className="flex items-center gap-2 px-4 py-2 bg-gradient-to-r from-blue-500 to-purple-600 rounded-lg text-white font-medium hover:opacity-90">
                    <Plus size={18} /> Add Account
                </button>
            </div>

            {stats && (
                <div className="grid grid-cols-4 gap-4 mb-6">
                    <div className="bg-surface/50 border border-gray-800 rounded-lg p-4"><div className="text-2xl font-bold text-white">{stats.total_accounts}</div><div className="text-sm text-gray-400">Total</div></div>
                    <div className="bg-surface/50 border border-gray-800 rounded-lg p-4"><div className="text-2xl font-bold text-green-400">{stats.active}</div><div className="text-sm text-gray-400">Active</div></div>
                    <div className="bg-surface/50 border border-gray-800 rounded-lg p-4"><div className="text-2xl font-bold text-yellow-400">{stats.rate_limited}</div><div className="text-sm text-gray-400">Rate Limited</div></div>
                    <div className="bg-surface/50 border border-gray-800 rounded-lg p-4"><div className="text-2xl font-bold text-blue-400">{stats.total_usage_today}/{stats.total_capacity_today}</div><div className="text-sm text-gray-400">Usage Today</div></div>
                </div>
            )}

            <div className="space-y-3">
                {accounts.length === 0 ? (
                    <div className="text-center py-12 text-gray-400"><Users size={48} className="mx-auto mb-4 opacity-50" /><p>No accounts added yet</p></div>
                ) : accounts.map(acc => (
                    <div key={acc.id} className="flex items-center justify-between p-4 bg-surface/50 rounded-lg border border-gray-800 hover:border-gray-700">
                        <div className="flex items-center gap-4">
                            <div className="w-10 h-10 rounded-full bg-gradient-to-br from-blue-500 to-purple-600 flex items-center justify-center"><Users size={20} className="text-white" /></div>
                            <div><div className="font-medium text-white">{acc.email}</div><div className="text-xs text-gray-400">ID: {acc.id}</div></div>
                        </div>
                        <div className="flex items-center gap-4">
                            <div className="w-24"><div className="text-xs text-gray-400 mb-1">Usage: {acc.daily_usage}/{acc.daily_limit}</div><div className="h-2 bg-gray-700 rounded-full overflow-hidden"><div className={`h-full ${(acc.daily_usage / acc.daily_limit) * 100 > 80 ? 'bg-red-500' : 'bg-green-500'}`} style={{ width: `${Math.min((acc.daily_usage / acc.daily_limit) * 100, 100)}%` }} /></div></div>
                            <StatusBadge status={acc.status} />
                            <button onClick={() => handleDelete(acc.id)} className="p-2 hover:bg-red-500/20 rounded-lg"><Trash2 size={16} className="text-gray-400 hover:text-red-400" /></button>
                        </div>
                    </div>
                ))}
            </div>

            {showAdd && (
                <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50">
                    <div className="bg-surface border border-gray-700 rounded-xl p-6 w-full max-w-md">
                        <h3 className="text-xl font-bold text-white mb-4">Add Gemini Account</h3>
                        <form onSubmit={handleAdd}>
                            <input type="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="your.email@gmail.com" className="w-full bg-background border border-gray-700 rounded-lg px-4 py-3 text-white mb-4" required />
                            <div className="flex gap-3">
                                <button type="button" onClick={() => setShowAdd(false)} className="flex-1 px-4 py-2 border border-gray-600 rounded-lg text-gray-300 hover:bg-gray-700">Cancel</button>
                                <button type="submit" className="flex-1 px-4 py-2 bg-gradient-to-r from-blue-500 to-purple-600 rounded-lg text-white font-medium">Add</button>
                            </div>
                        </form>
                    </div>
                </div>
            )}
        </div>
    );
};

// Prompt Panel
const PromptPanel = ({ onSelect }) => {
    const [prompts, setPrompts] = useState([]);
    const [categories, setCategories] = useState([]);
    const [selectedCat, setSelectedCat] = useState(null);
    const [search, setSearch] = useState('');
    const [loading, setLoading] = useState(true);

    const fetchPrompts = useCallback(async () => {
        const url = selectedCat ? `/api/prompts?category=${selectedCat}` : '/api/prompts';
        const data = await api.get(url);
        setPrompts(data.prompts || []);
        setCategories(data.categories || []);
        setLoading(false);
    }, [selectedCat]);

    useEffect(() => { fetchPrompts(); }, [fetchPrompts]);

    const handleRandom = async () => {
        const url = selectedCat ? `/api/prompts/random?category=${selectedCat}` : '/api/prompts/random';
        const data = await api.get(url);
        if (data.prompt && onSelect) onSelect(data.prompt);
    };

    const filtered = prompts.filter(p => p.text.toLowerCase().includes(search.toLowerCase()));

    if (loading) return <div className="flex justify-center py-20"><Loader2 className="animate-spin text-blue-500" size={32} /></div>;

    return (
        <div className="p-6">
            <div className="flex justify-between items-center mb-6">
                <div><h2 className="text-2xl font-bold text-white">Prompt Library</h2><p className="text-gray-400 text-sm">{prompts.length} prompts in {categories.length} categories</p></div>
                <div className="flex gap-2">
                    <button onClick={handleRandom} className="flex items-center gap-2 px-4 py-2 border border-gray-600 rounded-lg text-gray-300 hover:bg-gray-700"><Shuffle size={16} /> Random</button>
                </div>
            </div>

            <div className="flex gap-4 mb-6">
                <div className="relative flex-1"><Search size={18} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" /><input type="text" value={search} onChange={e => setSearch(e.target.value)} placeholder="Search prompts..." className="w-full bg-background border border-gray-700 rounded-lg pl-10 pr-4 py-2 text-white" /></div>
                <div className="flex gap-2">
                    <button onClick={() => setSelectedCat(null)} className={`px-3 py-2 rounded-lg text-sm ${!selectedCat ? 'bg-blue-500 text-white' : 'bg-gray-800 text-gray-400 hover:bg-gray-700'}`}>All</button>
                    {categories.map(cat => <button key={cat} onClick={() => setSelectedCat(cat)} className={`px-3 py-2 rounded-lg text-sm ${selectedCat === cat ? 'bg-blue-500 text-white' : 'bg-gray-800 text-gray-400 hover:bg-gray-700'}`}>{cat}</button>)}
                </div>
            </div>

            <div className="grid grid-cols-3 gap-4">
                {filtered.map(p => (
                    <div key={p.id} onClick={() => onSelect && onSelect(p)} className="bg-surface/50 border border-gray-800 rounded-lg p-4 hover:border-gray-600 cursor-pointer">
                        <span className={`px-2 py-0.5 rounded-full text-xs border mb-2 inline-block ${p.category === 'landscape' ? 'bg-green-500/20 text-green-400 border-green-500/30' : p.category === 'fantasy' ? 'bg-purple-500/20 text-purple-400 border-purple-500/30' : 'bg-blue-500/20 text-blue-400 border-blue-500/30'}`}>{p.category}</span>
                        <p className="text-sm text-gray-300 line-clamp-3">{p.text}</p>
                    </div>
                ))}
            </div>
        </div>
    );
};

// Queue Panel
const QueuePanel = ({ selectedPrompt, onPromptUsed }) => {
    const [requests, setRequests] = useState([]);
    const [stats, setStats] = useState(null);
    const [isRunning, setIsRunning] = useState(false);
    const [prompt, setPrompt] = useState('');
    const [viewReq, setViewReq] = useState(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => { if (selectedPrompt) { setPrompt(selectedPrompt.text); if (onPromptUsed) onPromptUsed(); } }, [selectedPrompt, onPromptUsed]);

    const fetchQueue = useCallback(async () => {
        const data = await api.get('/api/queue');
        setRequests(data.requests || []);
        setStats(data.stats || null);
        setIsRunning(data.is_running || false);
        setLoading(false);
    }, []);

    useEffect(() => { fetchQueue(); const i = setInterval(fetchQueue, 3000); return () => clearInterval(i); }, [fetchQueue]);

    const handleSubmit = async (e) => {
        e.preventDefault();
        if (!prompt.trim()) return;
        await api.post('/api/generate', { prompt: prompt.trim() });
        setPrompt(''); fetchQueue();
    };

    const handleToggle = async () => {
        await api.post(isRunning ? '/api/stop' : '/api/start', {});
        fetchQueue();
    };

    if (loading) return <div className="flex justify-center py-20"><Loader2 className="animate-spin text-blue-500" size={32} /></div>;

    return (
        <div className="p-6 flex flex-col h-full">
            <div className="flex justify-between items-center mb-6">
                <div><h2 className="text-2xl font-bold text-white">Generation Queue</h2><p className="text-gray-400 text-sm">{stats?.pending || 0} pending, {stats?.processing || 0} processing</p></div>
                <div className="flex gap-3">
                    <button onClick={fetchQueue} className="p-2 border border-gray-600 rounded-lg text-gray-300 hover:bg-gray-700"><RefreshCw size={18} /></button>
                    <button onClick={handleToggle} className={`flex items-center gap-2 px-4 py-2 rounded-lg font-medium ${isRunning ? 'bg-red-500/20 text-red-400 border border-red-500/30' : 'bg-green-500/20 text-green-400 border border-green-500/30'}`}>
                        {isRunning ? <><Pause size={18} /> Stop</> : <><Play size={18} /> Start</>}
                    </button>
                </div>
            </div>

            {stats && (
                <div className="grid grid-cols-4 gap-4 mb-6">
                    <div className="bg-surface/50 border border-gray-800 rounded-lg p-4"><div className="text-2xl font-bold text-yellow-400">{stats.pending}</div><div className="text-sm text-gray-400">Pending</div></div>
                    <div className="bg-surface/50 border border-gray-800 rounded-lg p-4"><div className="text-2xl font-bold text-blue-400">{stats.processing}</div><div className="text-sm text-gray-400">Processing</div></div>
                    <div className="bg-surface/50 border border-gray-800 rounded-lg p-4"><div className="text-2xl font-bold text-green-400">{stats.completed}</div><div className="text-sm text-gray-400">Completed</div></div>
                    <div className="bg-surface/50 border border-gray-800 rounded-lg p-4"><div className="text-2xl font-bold text-red-400">{stats.failed}</div><div className="text-sm text-gray-400">Failed</div></div>
                </div>
            )}

            <form onSubmit={handleSubmit} className="mb-6 flex gap-3">
                <input type="text" value={prompt} onChange={e => setPrompt(e.target.value)} placeholder="Enter a prompt to generate image..." className="flex-1 bg-background border border-gray-700 rounded-lg px-4 py-3 text-white" />
                <button type="submit" disabled={!prompt.trim()} className="px-6 py-3 bg-gradient-to-r from-blue-500 to-purple-600 rounded-lg text-white font-medium hover:opacity-90 disabled:opacity-50 flex items-center gap-2"><Image size={18} /> Generate</button>
            </form>

            <div className="flex-1 overflow-auto space-y-2">
                {requests.slice(0, 30).map(req => (
                    <div key={req.id} className="flex items-center gap-4 p-4 bg-surface/50 border border-gray-800 rounded-lg">
                        {req.status === 'processing' ? <Loader2 size={16} className="text-blue-400 animate-spin" /> : req.status === 'completed' ? <CheckCircle size={16} className="text-green-400" /> : req.status === 'failed' ? <XCircle size={16} className="text-red-400" /> : <Clock size={16} className="text-yellow-400" />}
                        <div className="flex-1 min-w-0"><p className="text-sm text-white truncate">{req.prompt}</p><div className="text-xs text-gray-400">ID: {req.id}</div></div>
                        {req.status === 'completed' && req.result_urls?.length > 0 && (
                            <button onClick={() => setViewReq(req)} className="p-2 hover:bg-gray-700 rounded-lg"><Eye size={16} className="text-gray-400" /></button>
                        )}
                        <StatusBadge status={req.status} />
                    </div>
                ))}
                {requests.length === 0 && <div className="text-center py-12 text-gray-400"><Image size={48} className="mx-auto mb-4 opacity-50" /><p>No requests yet</p></div>}
            </div>

            {viewReq && (
                <div className="fixed inset-0 bg-black/80 backdrop-blur-sm flex items-center justify-center z-50">
                    <div className="bg-surface border border-gray-700 rounded-xl p-6 max-w-4xl w-full max-h-[90vh] overflow-auto">
                        <div className="flex justify-between items-center mb-4">
                            <h3 className="text-lg font-bold text-white">Generated Images</h3>
                            <button onClick={() => setViewReq(null)} className="p-2 hover:bg-gray-700 rounded-lg"><X size={20} className="text-gray-400" /></button>
                        </div>
                        <p className="text-sm text-gray-400 mb-4 truncate">{viewReq.prompt}</p>
                        <div className="grid grid-cols-2 gap-4">
                            {viewReq.result_urls?.map((url, i) => <img key={i} src={url} alt={`Result ${i + 1}`} className="w-full h-64 object-cover rounded-lg bg-gray-800" />)}
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
};

// Main App
function App() {
    const [tab, setTab] = useState('queue');
    const [selectedPrompt, setSelectedPrompt] = useState(null);

    const handleSelectPrompt = (p) => { setSelectedPrompt(p); setTab('queue'); };
    const handlePromptUsed = () => setSelectedPrompt(null);

    return (
        <div className="flex flex-col h-screen bg-background text-white">
            <header className="flex items-center justify-between px-6 py-4 border-b border-gray-800 bg-surface/30">
                <div className="flex items-center gap-2">
                    <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-500 to-purple-600 flex items-center justify-center"><Sparkles size={18} className="text-white" /></div>
                    <h1 className="text-lg font-bold bg-gradient-to-r from-blue-400 to-purple-500 bg-clip-text text-transparent">Gemini Generator</h1>
                </div>
                <div className="flex gap-2">
                    <TabButton icon={Image} label="Queue" isActive={tab === 'queue'} onClick={() => setTab('queue')} />
                    <TabButton icon={FileText} label="Prompts" isActive={tab === 'prompts'} onClick={() => setTab('prompts')} />
                    <TabButton icon={Users} label="Accounts" isActive={tab === 'accounts'} onClick={() => setTab('accounts')} />
                </div>
            </header>
            <main className="flex-1 overflow-hidden">
                {tab === 'queue' && <QueuePanel selectedPrompt={selectedPrompt} onPromptUsed={handlePromptUsed} />}
                {tab === 'prompts' && <PromptPanel onSelect={handleSelectPrompt} />}
                {tab === 'accounts' && <AccountPanel />}
            </main>
        </div>
    );
}

export default App;
