const API_BASE = '/api';

async function apiCall(endpoint, options = {}) {
    try {
        const response = await fetch(`${API_BASE}${endpoint}`, {
            headers: { 'Content-Type': 'application/json', ...options.headers },
            ...options
        });
        return await response.json();
    } catch (error) {
        console.error('API Error:', error);
        return { success: false, error: error.message };
    }
}

async function fetchTransactions() {
    return await apiCall('/transactions');
}

async function fetchAccounts() {
    return await apiCall('/accounts');
}

async function fetchCategories() {
    return await apiCall('/categories');
}

async function fetchAuditLogs() {
    return await apiCall('/audit-logs');
}

async function fetchUsers() {
    return await apiCall('/users');
}

async function addTransaction(data) {
    return await apiCall('/add-transaction', {
        method: 'POST',
        body: JSON.stringify(data)
    });
}

async function deleteTransaction(id) {
    return await apiCall(`/delete-transaction/${id}`, {
        method: 'DELETE'
    });
}

async function getAccountSummary(accountId) {
    return await apiCall(`/account-summary/${accountId}`);
}

async function getTotalByType(accountId, type) {
    return await apiCall(`/total/${accountId}/${type}`);
}

document.addEventListener('DOMContentLoaded', function() {
    console.log('FinTrace loaded');
});