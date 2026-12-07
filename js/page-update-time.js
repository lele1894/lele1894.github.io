// 用页面的最后修改时间（即文件推送到服务器的时间）更新标题和顶部提示
(function () {
    'use strict';

    var baseTitle = document.title.replace(/\s+-\s+\d{4}年.*$/, '');
    var timeEl = document.getElementById('page-update-time');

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

    var lastModified = new Date(document.lastModified);
    if (isNaN(lastModified.getTime())) {
        return; // 保留模板中写入的时间作为兜底
    }

    var timeText = formatShanghaiTime(lastModified);
    document.title = baseTitle + ' - ' + timeText;
    if (timeEl) {
        timeEl.textContent = timeText;
    }
})();
