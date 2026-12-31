/* DSM desktop window. The interface itself is a plain page in an iframe, so
 * that it depends on DSM internals as little as possible. */
Ext.define("SYNO.SDS.ShortcutManager.Instance", {
    extend: "SYNO.SDS.AppInstance",
    appWindowName: "SYNO.SDS.ShortcutManager.MainWindow"
});

Ext.define("SYNO.SDS.ShortcutManager.MainWindow", {
    extend: "SYNO.SDS.AppWindow",
    constructor: function (config) {
        this.callParent([Ext.apply({
            width: 940,
            height: 660,
            minWidth: 740,
            minHeight: 460,
            layout: "fit",
            items: [{
                xtype: "box",
                autoEl: {
                    tag: "iframe",
                    src: "webman/3rdparty/ShortcutManager/index.html",
                    frameborder: "0",
                    style: "width:100%;height:100%;border:0"
                }
            }]
        }, config)]);
    }
});

/* DSM caches the app list in a root-owned directory and does not notice changes
 * to the config file. Restarting this package through the same API as Package
 * Center refreshes it. This runs in the DSM page, not in the iframe,
 * because DSM may close the window as soon as the package stops. */
SYNO.SDS.ShortcutManager.applyChanges = function () {
    var control = function (method, done) {
        SYNO.API.Request({
            api: "SYNO.Core.Package.Control",
            version: 1,
            method: method,
            timeout: 120000,
            params: {
                id: "ShortcutManager",
                dsm_apps: ["SYNO.SDS.ShortcutManager.Instance"]
            },
            callback: done
        });
    };
    var start = function (retries) {
        control("start", function (success) {
            if (success) {
                window.location.reload();
            } else if (retries > 0) {
                window.setTimeout(function () { start(retries - 1); }, 3000);
            } else {
                window.alert("Shortcut Manager did not start again. Start it in Package Center.");
            }
        });
    };
    // Start even if the stop request failed, so the package is never left stopped.
    control("stop", function () { start(2); });
};
