// 让页面标题和顶部提示中的当前时间自动刷新（北京时间）
(function () {
    'use strict';

    var baseTitle = document.title.replace(/\s+-\s+\d{4}年.*$/, '');
    var liveEl = document.getElementById('live-time');

    function formatShanghaiTime(date) {
        var parts = new Intl.DateTimeFormat('zh-CN', {
            timeZone: 'Asia/Shanghai',
            year: 'numeric',
            month: '2-digit',
            day: '2-digit',
            hour: '2-digit',
            minute: '2-digit',
            hourCycle: 'h23'
        }).formatToParts(date);

        var values = {};
        parts.forEach(function (part) {
            values[part.type] = part.value;
        });

        return values.year + '年' + values.month + '月' + values.day + '日 ' +
            values.hour + ':' + values.minute;
    }

    function refreshTime() {
        var now = formatShanghaiTime(new Date());
        document.title = baseTitle + ' - ' + now;
        if (liveEl) {
            liveEl.textContent = now;
        }
    }

    refreshTime();
    setInterval(refreshTime, 30000);
})();
