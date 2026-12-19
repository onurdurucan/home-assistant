import { createInertiaApp } from '@inertiajs/vue3'
import { createApp, h } from 'vue'
import './style.css'

const pages = import.meta.glob('./pages/**/*.vue', { eager: true })

createInertiaApp({
  resolve: (name) => {
    const page = pages[`./pages/${name}.vue`]
    if (!page) throw new Error(`Page not found: ${name}`)
    return page
  },
  setup({ el, App, props, plugin }) {
    createApp({ render: () => h(App, props) }).use(plugin).mount(el)
  },
  // Use Django's CSRF names
  http: { xsrfCookieName: 'csrftoken', xsrfHeaderName: 'X-CSRFToken' },
})
