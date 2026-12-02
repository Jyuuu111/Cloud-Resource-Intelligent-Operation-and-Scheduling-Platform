import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import { createPinia } from 'pinia'
import permission from './directives/permission'
import './assets/styles.css'

import * as echarts from 'echarts'

import dataV from '@jiaminghi/data-view'

const app = createApp(App)

app.config.globalProperties.$echarts = echarts
app.directive('permission', permission)

app.use(createPinia())
app.use(router)
app.use(dataV)

app.mount('#app')
