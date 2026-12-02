import request from './request'
export const getAdminDashboard=()=>request.get('/api/admin/dashboard')
export const getAdminSystemHealth=()=>request.get('/api/admin/modules/system')
