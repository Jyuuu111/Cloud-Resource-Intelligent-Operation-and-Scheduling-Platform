module.exports = {
  publicPath: process.env.NODE_ENV === 'production' ? './' : '/',
  outputDir: 'dist',

  devServer: {
    port: 8082,
    historyApiFallback: {
      // API clients must not receive index.html when a proxy/route is missing.
      htmlAcceptHeaders: ['text/html', 'application/xhtml+xml'],
      disableDotRule: true,
      rewrites: [
        {
          from: /^\/api\/.*$/,
          to: context => context.parsedUrl.pathname
        },
        {
          from: /./,
          to: '/index.html'
        }
      ]
    },

    proxy: {
      '/api': {
        target: 'http://127.0.0.1:5100',
        changeOrigin: true,
        secure: false
      }
    }
  },

  // 使用轮询方式监听文件变化，避免 Windows 下的 Watchpack Error
  configureWebpack: {
    watchOptions: {
      poll: 1000,
      aggregateTimeout: 300,
      ignored: /node_modules/
    }
  }
}
