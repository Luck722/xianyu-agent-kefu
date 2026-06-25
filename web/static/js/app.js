const { createApp, ref, computed, onMounted, onUnmounted, watch, nextTick } = Vue;



createApp({

  setup() {

    const page = ref('dashboard');

    const loading = ref(false);

    const starting = ref(false);

    const running = ref(false);

    const paused = ref(false);

    const lastError = ref(null);

    const summary = ref({});

    const trend = ref([]);

    const orderDist = ref([]);

    const conversations = ref([]);

    const products = ref([]);

    const config = ref({});

    const logs = ref([]);

    const logBox = ref(null);

    const trendChartRef = ref(null);

    const orderChartRef = ref(null);

    const tableKey = ref(0);
    const productDialogVisible = ref(false);
    const productFormMode = ref('add');
    const productSaving = ref(false);
    const productForm = ref({ item_id: '', title: '', price: '', notes: '' });



    let trendChart = null;

    let orderChart = null;

    let pollTimer = null;

    let ws = null;



    const pageTitle = computed(() => ({

      dashboard: '数据看板', conversations: '对话记录',

      products: '商品管理', settings: '系统状态',

    }[page.value]));



    const statusText = computed(() => {

      if (lastError.value) return '异常: ' + lastError.value;

      if (running.value && paused.value) return '已暂停';

      if (running.value) return '运行中';

      return '已停止';

    });



    const statusTagType = computed(() => {

      if (lastError.value) return 'danger';

      if (running.value && paused.value) return 'warning';

      if (running.value) return 'success';

      return 'info';

    });



    const metrics = computed(() => [

      { key: 'replies', label: '今日接待', value: summary.value.today_replies || 0, sub: '自动回复次数', color: '#409eff' },

      { key: 'response', label: '平均响应', value: (summary.value.avg_response_sec || 0) + 's', sub: '从收到消息到发出回复', color: '#67c23a' },

      { key: 'auto', label: '自动回复率', value: (summary.value.auto_rate || 0) + '%', sub: '自动 / 总回复', color: '#e6a23c' },

      { key: 'inactive', label: 'Inactive 触发', value: summary.value.inactive_count || 0, sub: '沉默用户跟进 ' + (summary.value.merge_count || 0) + ' 次合并', color: '#909399' },

    ]);



    const recentConversations = computed(() => conversations.value.slice(0, 10));



    function fmt(v) {

      return (v !== null && v !== undefined && String(v).trim() !== '') ? v : '-';

    }



    function fmtMs(ms) {

      return ms ? (ms / 1000).toFixed(1) + 's' : '-';

    }



    async function api(path, opts = {}) {

      const res = await fetch(path, opts);

      if (!res.ok) throw new Error('HTTP ' + res.status);

      return res.json();

    }



    async function fetchStatus() {

      const s = await api('/api/control/status');

      running.value = s.running;

      paused.value = s.paused;

      lastError.value = s.last_error;

      if (s.running) starting.value = false;

    }



    async function fetchSummary() {

      summary.value = await api('/api/dashboard/summary');

    }



    async function fetchTrend() {

      trend.value = await api('/api/dashboard/trend?days=7');

    }



    async function fetchOrderDist() {

      orderDist.value = await api('/api/dashboard/order-distribution');

    }



    async function fetchConversations() {

      conversations.value = await api('/api/conversations/recent?limit=50');

    }



    async function fetchProducts() {

      products.value = await api('/api/products');

    }

    function openAddProductDialog() {
      productFormMode.value = 'add';
      productForm.value = { item_id: '', title: '', price: '', notes: '' };
      productDialogVisible.value = true;
    }

    function openProductDialog(row) {
      if (!row || !row.item_id) {
        openAddProductDialog();
        return;
      }
      productFormMode.value = 'edit';
      productForm.value = {
        item_id: String(row.item_id || ''),
        title: String(row.title || ''),
        price: String(row.price || '').replace(/^¥/, ''),
        notes: String(row.notes || ''),
      };
      productDialogVisible.value = true;
    }

    async function saveProduct() {
      const f = productForm.value;
      const itemId = (f.item_id || '').trim();
      const title = (f.title || '').trim();
      const price = (f.price || '').trim().replace(/^¥/, '');
      const notes = (f.notes || '').trim();
      if (!itemId && productFormMode.value === 'add') {
        ElementPlus.ElMessage({ message: '请填写商品 ID', type: 'warning' });
        return;
      }
      if (!title) {
        ElementPlus.ElMessage({ message: '请填写标题', type: 'warning' });
        return;
      }
      productSaving.value = true;
      try {
        let res;
        if (productFormMode.value === 'add') {
          res = await api('/api/products', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ item_id: itemId, title, price, notes }),
          });
        } else {
          res = await api('/api/products/' + encodeURIComponent(itemId), {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ title, price, notes }),
          });
        }
        ElementPlus.ElMessage({ message: res.message, type: res.ok ? 'success' : 'warning' });
        if (res.ok) {
          productDialogVisible.value = false;
          await fetchProducts();
        }
      } catch (e) {
        ElementPlus.ElMessage({ message: '保存失败', type: 'error' });
      } finally {
        productSaving.value = false;
      }
    }

    async function removeProduct(row) {
      try {
        await ElementPlus.ElMessageBox.confirm(
          `确定删除商品「${row.title || row.item_id}」吗？`,
          '删除确认',
          { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
        );
        const res = await api('/api/products/' + encodeURIComponent(row.item_id), { method: 'DELETE' });
        ElementPlus.ElMessage({ message: res.message, type: res.ok ? 'success' : 'warning' });
        if (res.ok) await fetchProducts();
      } catch (e) {
        if (e !== 'cancel') ElementPlus.ElMessage({ message: '删除失败', type: 'error' });
      }
    }



    async function fetchConfig() {

      config.value = await api('/api/config');

    }



    function disposeCharts() {

      if (trendChart) { trendChart.dispose(); trendChart = null; }

      if (orderChart) { orderChart.dispose(); orderChart = null; }

    }



    function renderTrendChart() {

      const el = trendChartRef.value;

      if (!el || typeof echarts === 'undefined') return;

      if (trendChart) trendChart.dispose();

      trendChart = echarts.init(el);

      const dates = trend.value.map(d => String(d.date).slice(5));

      trendChart.setOption({

        tooltip: { trigger: 'axis' },

        legend: { data: ['回复', 'Inactive', '错误'] },

        grid: { left: 48, right: 24, bottom: 32, top: 48 },

        xAxis: { type: 'category', data: dates.length ? dates : ['暂无'] },

        yAxis: { type: 'value', minInterval: 1 },

        series: [

          { name: '回复', type: 'line', smooth: true, data: trend.value.map(d => d.replies || 0), areaStyle: { opacity: 0.12 }, itemStyle: { color: '#409eff' } },

          { name: 'Inactive', type: 'line', smooth: true, data: trend.value.map(d => d.inactive || 0), itemStyle: { color: '#e6a23c' } },

          { name: '错误', type: 'line', smooth: true, data: trend.value.map(d => d.errors || 0), itemStyle: { color: '#f56c6c' } },

        ],

      }, true);

    }



    function renderOrderChart() {

      const el = orderChartRef.value;

      if (!el || typeof echarts === 'undefined') return;

      if (orderChart) orderChart.dispose();

      orderChart = echarts.init(el);

      const data = orderDist.value.length

        ? orderDist.value.map(d => ({ name: d.status || '未知', value: d.count || 0 }))

        : [{ name: '暂无数据', value: 1 }];

      orderChart.setOption({

        tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },

        legend: { bottom: 0 },

        series: [{

          type: 'pie', radius: ['38%', '62%'], center: ['50%', '45%'],

          data,

          label: { formatter: '{b}\n{d}%' },

        }],

      }, true);

    }



    async function renderCharts() {

      if (page.value !== 'dashboard') return;

      await nextTick();

      await new Promise(r => setTimeout(r, 120));

      renderTrendChart();

      renderOrderChart();

      trendChart && trendChart.resize();

      orderChart && orderChart.resize();

    }



    async function refreshAll() {

      loading.value = true;

      try {

        await Promise.all([

          fetchStatus(), fetchSummary(), fetchTrend(),

          fetchOrderDist(), fetchConversations(), fetchProducts(), fetchConfig(),

        ]);

        await renderCharts();

      } finally {

        loading.value = false;

      }

    }



    async function control(action) {

      if (action === 'start') starting.value = true;

      const res = await api('/api/control/' + action, { method: 'POST' });

      ElementPlus.ElMessage({ message: res.message, type: res.ok ? 'success' : 'warning' });

      setTimeout(fetchStatus, 1500);

    }



    async function seedDemo() {

      const res = await api('/api/dashboard/seed-demo', { method: 'POST' });

      ElementPlus.ElMessage({ message: res.message, type: res.ok ? 'success' : 'error' });

      if (res.ok) refreshAll();

    }



    function connectWs() {

      const proto = location.protocol === 'https:' ? 'wss' : 'ws';

      ws = new WebSocket(proto + '://' + location.host + '/ws/logs');

      ws.onmessage = (e) => {

        try {

          const data = JSON.parse(e.data);

          if (data.type === 'log') {

            logs.value.push({ level: data.level, message: data.message });

            if (logs.value.length > 200) logs.value.shift();

          } else if (data.type === 'conversation') {

            refreshAll();

          }

        } catch (_) {}

      };

      ws.onclose = () => setTimeout(connectWs, 3000);

    }



    watch(page, async (p) => {

      tableKey.value += 1;

      if (p === 'dashboard') {

        disposeCharts();

        await Promise.all([fetchConversations(), fetchTrend(), fetchOrderDist(), fetchSummary()]);

        await renderCharts();

      } else if (p === 'conversations') {

        disposeCharts();

        await fetchConversations();

      } else if (p === 'products') {

        disposeCharts();

        await fetchProducts();

      } else {

        disposeCharts();

      }

    });



    onMounted(() => {

      refreshAll();

      connectWs();

      pollTimer = setInterval(async () => {

        fetchStatus();

        if (page.value === 'dashboard') {

          await fetchSummary();

          await fetchConversations();

          await fetchTrend();

          await fetchOrderDist();

          await renderCharts();

        }

      }, 10000);

      window.addEventListener('resize', () => {

        trendChart && trendChart.resize();

        orderChart && orderChart.resize();

      });

    });



    onUnmounted(() => {

      clearInterval(pollTimer);

      ws && ws.close();

      disposeCharts();

    });



    return {

      page, pageTitle, loading, starting, running, paused,

      statusText, statusTagType, metrics, conversations, recentConversations,

      products, tableKey,
      productDialogVisible, productFormMode, productForm, productSaving,
      config, logs, logBox, trendChartRef, orderChartRef,
      fmt, fmtMs, refreshAll, control, seedDemo,
      fetchProducts,
      openAddProductDialog, openProductDialog, saveProduct, removeProduct,

    };

  },

}).use(ElementPlus).mount('#app');

