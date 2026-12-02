import request from './request'
export const getCurrentUser=()=>request.get('/api/auth/current-user')
export const getAdminAccount=()=>request.get('/api/admin/account')
export const logoutAccount=()=>request.post('/api/auth/logout')
