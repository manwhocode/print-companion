import Vue from 'vue'
import VueRouter, { type RouteConfig } from 'vue-router'

import store from '@/store'
import U1Companion from '@/views/U1Filaments.vue'

// Only Companion is part of the initial page. Vue Router caches each resolved view.
const Dashboard = () => import('@/views/Dashboard.vue')
const Console = () => import('@/views/Console.vue')
const GcodePreview = () => import('@/views/GcodePreview.vue')
const Jobs = () => import('@/views/Jobs.vue')
const Tune = () => import('@/views/Tune.vue')
const Diagnostics = () => import('@/views/Diagnostics.vue')
const History = () => import('@/views/History.vue')
const Timelapse = () => import('@/views/Timelapse.vue')
const Configure = () => import('@/views/Configure.vue')
const System = () => import('@/views/System.vue')
const Settings = () => import('@/views/Settings.vue')
const AppSettingsNav = () => import('@/components/layout/AppSettingsNav.vue')
const MacroCategorySettings = () => import('@/components/settings/macros/MacroCategorySettings.vue')
const FullscreenCamera = () => import('@/views/FullscreenCamera.vue')
const NotFound = () => import('@/views/NotFound.vue')
const Login = () => import('@/views/Login.vue')
const Icons = () => import('@/views/Icons.vue')

Vue.use(VueRouter)

// The initial navigation may run before Vuex injects $store into the root Vue instance.
const isAuthenticated = (): boolean => (
  store.state.auth.authenticated ||
  !store.state.socket.apiConnected
)

const defaultRouteConfig: Partial<RouteConfig> = {
  beforeEnter: (to, from, next) => {
    if (isAuthenticated()) {
      next()
    } else {
      next({ name: 'login' })
    }
  },
  meta: {
    fileDropRoot: 'gcodes'
  }
}

const routes: Array<RouteConfig> = [
  {
    path: '/u1-filaments',
    name: 'u1_filaments',
    component: U1Companion,
    ...defaultRouteConfig
  },
  {
    path: '/',
    name: 'home',
    component: Dashboard,
    ...defaultRouteConfig,
    meta: {
      ...defaultRouteConfig.meta,
      dashboard: true
    }
  },
  {
    path: '/console',
    name: 'console',
    component: Console,
    ...defaultRouteConfig
  },
  {
    path: '/jobs',
    name: 'jobs',
    component: Jobs,
    ...defaultRouteConfig
  },
  {
    path: '/tune',
    name: 'tune',
    component: Tune,
    ...defaultRouteConfig
  },
  {
    path: '/diagnostics',
    name: 'diagnostics',
    component: Diagnostics,
    ...defaultRouteConfig,
    meta: {
      ...defaultRouteConfig.meta,
      dashboard: true
    }
  },
  {
    path: '/timelapse',
    name: 'timelapse',
    component: Timelapse,
    ...defaultRouteConfig,
    meta: {
      fileDropRoot: 'timelapse'
    }
  },
  {
    path: '/history',
    name: 'history',
    component: History,
    ...defaultRouteConfig
  },
  {
    path: '/system',
    name: 'system',
    component: System,
    ...defaultRouteConfig
  },
  {
    path: '/configure',
    name: 'configure',
    component: Configure,
    ...defaultRouteConfig,
    meta: {}
  },
  {
    path: '/settings',
    name: 'settings',
    ...defaultRouteConfig,
    meta: {
      hasSubNavigation: true
    },
    components: {
      default: Settings,
      navigation: AppSettingsNav
    },
    children: [
      {
        path: 'macros/:categoryId',
        name: 'macro_category_settings',
        meta: {
          hasSubNavigation: true
        },
        components: {
          default: MacroCategorySettings,
          navigation: AppSettingsNav
        }
      }
    ]
  },
  {
    path: '/camera/:cameraId',
    name: 'camera',
    component: FullscreenCamera,
    ...defaultRouteConfig
  },
  {
    path: '/preview',
    name: 'gcode_preview',
    component: GcodePreview,
    ...defaultRouteConfig
  },
  {
    path: '/login',
    name: 'login',
    component: Login,
    beforeEnter: (to, from, next) => {
      if (isAuthenticated()) {
        next({ name: 'home' })
      } else {
        next()
      }
    },
    meta: {
      fillHeight: true
    }
  },
  {
    path: '/icons',
    name: 'icons',
    component: Icons
  },
  {
    path: '*',
    name: 'not_found',
    component: NotFound
  }
]

const router = new VueRouter({
  base: import.meta.env.BASE_URL,
  routes,
  scrollBehavior: (to, from, savedPosition) => {
    if (savedPosition) return savedPosition
    if (to.hash) {
      return {
        selector: to.hash,
        offset: { x: 0, y: 60 },
        behavior: 'smooth'
      }
    }
    return { x: 0, y: 0 }
  }
})

router.beforeEach((to, from, next) => {
  store.commit('config/setContainerColumnCount', 2)
  store.commit('config/setLayoutMode', false)
  next()
})

declare module 'vue-router' {
  interface RouteMeta {
    fillHeight?: boolean
    hasSubNavigation?: boolean
    fileDropRoot?: string
  }
}

export default router
