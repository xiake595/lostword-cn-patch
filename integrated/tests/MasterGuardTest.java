package tlw.cn;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.HashMap;
import java.util.Map;

/**
 * 桌面测试 MasterGuard（T2.6），不需要 Android：
 *
 * <pre>
 *   javac -d build/test src/tlw/cn/MasterGuard.java tests/MasterGuardTest.java
 *   java -cp build/test tlw.cn.MasterGuardTest [&lt;设备主表清单&gt; &lt;tlw_cn.base&gt; &lt;预期跳过数&gt;]
 * </pre>
 * 不带参数只跑合成用例；带参数时再用真实清单核对跳过数量。
 */
public final class MasterGuardTest {

    private static int failures;

    private static void check(boolean ok, String what) {
        System.out.println((ok ? "ok   " : "FAIL ") + what);
        if (!ok) {
            failures++;
        }
    }

    private static String hex(char c) {
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < 32; i++) {
            sb.append(c);
        }
        return sb.toString();
    }

    public static void main(String[] args) throws Exception {
        final String a = hex('a'), b = hex('b'), c = hex('c'), n1 = hex('1'), n2 = hex('2'), n3 = hex('3');
        // 字段顺序不同、带数组、带外层嵌套对象，都要能解析
        String catalog = "{\"AssetInfos\":[{\"Key\":1,\"Name\":\"" + n1 + "\",\"Hash\":\"" + a.toUpperCase()
                + "\",\"AssetPaths\":[\"Assets/East/Master/X.bytes\"],\"DownloadBundle\":[]},"
                + "{\"Hash\":\"" + c + "\",\"Size\":5,\"Name\":\"" + n2 + "\"}],"
                + "\"Unit\":{\"inner\":{\"Name\":\"" + n3 + "\",\"Hash\":\"" + b + "\"}}}";
        Map<String, String> dev = MasterGuard.parseCatalog(catalog);
        check(dev.size() == 3 && a.equals(dev.get(n1)) && c.equals(dev.get(n2)) && b.equals(dev.get(n3)),
                "parseCatalog: order-independent, lower-cased, nested objects");
        Map<String, String> base = MasterGuard.parseBase("# comment\n" + n1 + "\t" + a + "\r\n" + n2 + "\t" + b
                + "\n\nbad line\n" + hex('4') + "\t" + a + "\n");
        check(base.size() == 3, "parseBase: ignores comments, blanks, malformed lines; tolerates CRLF");

        MasterGuard g = new MasterGuard(base, dev);
        check(g.active(), "active with both maps");
        check(g.skipReason(n1) == null, "same hash -> write");
        check(g.skipReason(n2) != null, "device hash differs from base -> keep official (skip)");
        check(g.skipReason(n3) == null, "table not in base -> write");
        check(g.skipReason(hex('4')) == null, "table not in device catalog -> write");
        check(g.skipReason(n2.toUpperCase()) != null, "name lookup is case-insensitive");

        check(new MasterGuard(new HashMap<String, String>(), dev).skipReason(n2) == null,
                "no base (old APK / old pack) -> write everything");
        check(new MasterGuard(base, null).skipReason(n2) == null, "no device catalog (fresh install) -> write");
        check(new MasterGuard(base, MasterGuard.parseCatalog("not json")).skipReason(n2) == null,
                "unreadable device catalog -> write");
        check(MasterGuard.parseBase(null).isEmpty() && MasterGuard.parseCatalog(null).isEmpty(), "null input");

        if (args.length == 3) {
            Map<String, String> realDev = MasterGuard.parseCatalog(
                    new String(Files.readAllBytes(Paths.get(args[0])), StandardCharsets.UTF_8));
            Map<String, String> realBase = MasterGuard.parseBase(
                    new String(Files.readAllBytes(Paths.get(args[1])), StandardCharsets.UTF_8));
            MasterGuard rg = new MasterGuard(realBase, realDev);
            int skip = 0;
            for (String name : realBase.keySet()) {
                if (rg.skipReason(name) != null) {
                    skip++;
                }
            }
            System.out.println("real: catalog=" + realDev.size() + " base=" + realBase.size() + " skip=" + skip);
            check(skip == Integer.parseInt(args[2]), "real data: expected " + args[2] + " skipped tables");
        }
        System.out.println(failures == 0 ? "ALL PASSED" : failures + " FAILED");
        System.exit(failures == 0 ? 0 : 1);
    }
}
