import axios from 'axios'

const request = axios.create({
  baseURL: process.env.VUE_APP_API_BASE_URL || '',
  timeout: 30000
})

request.interceptors.request.use(config => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

request.interceptors.response.use(
  response => response.data,
  error => {
    const status = error?.response?.status
    if(status===401){localStorage.removeItem('isLoggedIn');localStorage.removeItem('loginTime');localStorage.removeItem('token');if(!window.location.hash.startsWith('#/login'))window.location.hash='/login'}
    error.message=error?.response?.data?.message||error.message
    return Promise.reject(error)
  }
)

export default request
