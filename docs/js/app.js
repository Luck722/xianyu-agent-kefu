const { createApp, ref, computed, onMounted, onUnmounted, watch, nextTick } = Vue;

createApp({
  setup() {
    const page = ref('dashboard');
    const loading = ref(false);
    const tableKey = ref(0);
    const summary = ref({ ...window.DEMO_DATA.summary });
    const trend = ref([...window.DEMO_DATA.trend]);
    const orderDist = ref([...window.DEMO_DATA.orderDist]);
    const conversations = ref([...window.DEMO_DATA.conversations]);
    const products = ref(window.DEMO_DATA.products.map(p => ({ ...p })));
    const config = ref({ ...window.DEMO_DATA.config });
    const logs = ref([...window.DEMO_DATA.logs]);
    const trendChartRef = ref(null);
    const orderChartRef = ref(null);
    const productDialogVisible = ref(false);
    const productFormMode = ref('add');
    const productSaving = ref(false);
    const productForm = ref({ item_id: '', title: '', price: '', notes: '' });

    let trendChart = null;
    let orderChart = null;

    const pageTitle = computed(() => ({
      dashboard: '数据看板', conversations: '对话记录',
      products: '商品管理', settings: '系统状态',
    }[page.value]));

    const statusText = computed(() => '演示模式');
    const statusTagType = computed(() => 'warning');

    const metrics = computed(() => [
      { key: 'replies', label: '今日接待', value: summary.value.today_replies || 0, sub: '自动回复次数', color: '#409eff' },
      { key: 'response', label: '平均响应', value: (summary.value.avg_response_sec || 0) + 's', sub: '从收到消息到发出回复', color: '#67c23a' },
      { key: 'auto', label: '自动回复率', value: (summary.value.auto_rate || 0) + '%', sub: '自动 / 总回复', color: '#e6a23c' },
      { key: 'inactive', label: 'Inactive 触发', value: summary.value.inactive_count || 0, sub: '沉默用户跟进 ' + (summary.value.merge_count || 0) + ' 次合并', color: '#909399' },
    ]);

    const recentConversations = computed(() =>
      conversations.value.filter(c => c.event_type === 'reply').slice(0, 10)
    );

    function fmt(v) {
      return (v !== null && v !== undefined && String(v).trim() !== '') ? v : '-';
    }

    function fmtMs(ms) {
      return ms ? (ms / 1000).toFixed(1) + 's' : '-';
    }

    function nowStr() {
      const d = new Date();
      const p = n => String(n).padStart(2, '0');
      return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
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
      trendChart.setOption({
        tooltip: { trigger: 'axis' },
        legend: { data: ['回复', 'Inactive', '错误'] },
        grid: { left: 48, right: 24, bottom: 32, top: 48 },
        xAxis: { type: 'category', data: trend.value.map(d => String(d.date).slice(5)) },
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
      orderChart.setOption({
        tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
        legend: { bottom: 0 },
        series: [{
          type: 'pie', radius: ['38%', '62%'], center: ['50%', '45%'],
          data: orderDist.value.map(d => ({ name: d.status, value: d.count })),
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

    function refreshAll() {
      loading.value = true;
      setTimeout(async () => {
        summary.value = { ...window.DEMO_DATA.summary };
        trend.value = [...window.DEMO_DATA.trend];
        orderDist.value = [...window.DEMO_DATA.orderDist];
        conversations.value = [...window.DEMO_DATA.conversations];
        products.value = window.DEMO_DATA.products.map(p => ({ ...p }));
        await renderCharts();
        loading.value = false;
        ElementPlus.ElMessage({ message: '演示数据已刷新', type: 'success' });
      }, 300);
    }

    function demoHint() {
      ElementPlus.ElMessage({ message: '在线演示仅展示看板，RPA 需在本地运行完整版', type: 'info' });
    }

    function openAddProductDialog() {
      productFormMode.value = 'add';
      productForm.value = { item_id: '', title: '', price: '', notes: '' };
      productDialogVisible.value = true;
    }

    function openProductDialog(row) {
      if (!row || !row.item_id) { openAddProductDialog(); return; }
      productFormMode.value = 'edit';
      productForm.value = {
        item_id: String(row.item_id),
        title: String(row.title || ''),
        price: String(row.price || '').replace(/^¥/, ''),
        notes: String(row.notes || ''),
      };
      productDialogVisible.value = true;
    }

    function saveProduct() {
      const f = productForm.value;
      const itemId = (f.item_id || '').trim();
      const title = (f.title || '').trim();
      if (!itemId || !title) {
        ElementPlus.ElMessage({ message: '请填写商品 ID 和标题', type: 'warning' });
        return;
      }
      productSaving.value = true;
      setTimeout(() => {
        const row = {
          item_id: itemId,
          title,
          price: (f.price || '').trim(),
          notes: (f.notes || '').trim(),
          updated_at: nowStr(),
        };
        if (productFormMode.value === 'add') {
          products.value.unshift(row);
          ElementPlus.ElMessage({ message: '演示：商品已添加（仅当前页面有效）', type: 'success' });
        } else {
          const i = products.value.findIndex(p => p.item_id === itemId);
          if (i >= 0) products.value[i] = row;
          ElementPlus.ElMessage({ message: '演示：商品已更新（仅当前页面有效）', type: 'success' });
        }
        productDialogVisible.value = false;
        productSaving.value = false;
      }, 400);
    }

    function removeProduct(row) {
      ElementPlus.ElMessageBox.confirm(
        `演示环境：确定删除「${row.title || row.item_id}」吗？`,
        '删除确认',
        { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
      ).then(() => {
        products.value = products.value.filter(p => p.item_id !== row.item_id);
        ElementPlus.ElMessage({ message: '演示：已删除（仅当前页面有效）', type: 'success' });
      }).catch(() => {});
    }

    watch(page, async (p) => {
      tableKey.value += 1;
      if (p === 'dashboard') {
        disposeCharts();
        await renderCharts();
      } else {
        disposeCharts();
      }
    });

    onMounted(async () => {
      await renderCharts();
      window.addEventListener('resize', () => {
        trendChart && trendChart.resize();
        orderChart && orderChart.resize();
      });
    });

    onUnmounted(() => disposeCharts());

    return {
      page, pageTitle, loading, statusText, statusTagType,
      metrics, conversations, recentConversations, products, tableKey,
      config, logs, trendChartRef, orderChartRef,
      productDialogVisible, productFormMode, productForm, productSaving,
      fmt, fmtMs, refreshAll, demoHint,
      openAddProductDialog, openProductDialog, saveProduct, removeProduct,
    };
  },
}).use(ElementPlus).mount('#app');
