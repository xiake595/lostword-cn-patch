package tlw.cn;

import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 热更新防护（T2.6）：决定某张汉化主表能不能写进游戏缓存。
 *
 * <p><b>问题</b>：服务器会在同一客户端版本内热更新主表。热更不改缓存文件名，只改内容；游戏下载新表后
 * 在本地主表清单（{@code files/cache/6d7c73da…}）里记下新的 {@code Hash}，之后只认清单、不再校验文件。
 * 如果汉化包是按旧版官方表生成的，安装器把它写进去，就会盖掉游戏已经下载的新表，而游戏不会察觉，
 * 新活动、新兑换、新漫画因此缺失（2026-12-11 实测，见 docs/M2-STATUS.md 第九节）。</p>
 *
 * <p><b>规则</b>：数据包记录每张主表生成时依据的官方 md5（{@code assets/tlw_cn.base}，
 * 每行 {@code <缓存文件名>\t<md5>}）。只有设备清单里这张表的 {@code Hash} 等于这个 md5 时才写入；
 * 不相等说明游戏手里的官方版本和我们生成时用的不是同一份（通常是服务器已经更新），这张表就跳过，
 * 保留游戏的官方表（这张表暂时显示英文，但内容完整），等出新包。</p>
 *
 * <p>信息不全时退回原来的行为（全部写入）：没有 base 清单（旧 APK / 旧数据包）、设备上没有主表清单
 * （首次安装，游戏还没联网）、或者两边都没有列这张表。</p>
 *
 * <p>本类只用 JDK，不依赖 Android，可以在电脑上单独编译测试（{@code integrated/tests/MasterGuardTest.java}）。</p>
 */
final class MasterGuard {

    /** 游戏的主表清单文件名（在 files/cache/ 下；版本内不变）。 */
    static final String CATALOG_NAME = "6d7c73da9f77e827b76d4bf384bb509b";

    private static final Pattern OBJECT = Pattern.compile("\\{[^{}]*\\}");
    private static final Pattern NAME = Pattern.compile("\"Name\"\\s*:\\s*\"([0-9A-Fa-f]{32})\"");
    private static final Pattern HASH = Pattern.compile("\"Hash\"\\s*:\\s*\"([0-9A-Fa-f]{32})\"");

    private final Map<String, String> base;
    private final Map<String, String> device;

    MasterGuard(Map<String, String> base, Map<String, String> device) {
        this.base = base == null ? Collections.<String, String>emptyMap() : base;
        this.device = device;
    }

    /** 防护是否生效（两份清单都拿到了）；不生效时 {@link #skipReason} 永远返回 null。 */
    boolean active() {
        return !base.isEmpty() && device != null && !device.isEmpty();
    }

    /** null 表示照常写入；否则返回跳过原因（写进 install.log）。 */
    String skipReason(String name) {
        if (!active()) {
            return null;
        }
        final String want = base.get(name.toLowerCase());
        if (want == null) {
            return null;
        }
        final String have = device.get(name.toLowerCase());
        if (have == null || have.equals(want)) {
            return null;
        }
        return "device catalog hash " + have + " != pack base " + want;
    }

    /** 解析 {@code assets/tlw_cn.base}：每行 {@code <name>\t<md5>}，空行和 # 注释忽略。 */
    static Map<String, String> parseBase(String text) {
        Map<String, String> out = new HashMap<String, String>();
        if (text == null) {
            return out;
        }
        for (String line : text.split("\n")) {
            line = line.trim();
            if (line.length() == 0 || line.startsWith("#")) {
                continue;
            }
            String[] parts = line.split("\t");
            if (parts.length >= 2 && parts[0].trim().length() == 32 && parts[1].trim().length() == 32) {
                out.put(parts[0].trim().toLowerCase(), parts[1].trim().toLowerCase());
            }
        }
        return out;
    }

    /**
     * 从游戏主表清单（JSON）取出 {@code Name -> Hash}。不用 org.json，便于桌面测试；
     * 只看最内层的 {@code {...}} 对象，字段顺序无关。解析不到任何条目返回空表。
     */
    static Map<String, String> parseCatalog(String json) {
        Map<String, String> out = new HashMap<String, String>();
        if (json == null) {
            return out;
        }
        Matcher obj = OBJECT.matcher(json);
        while (obj.find()) {
            String o = obj.group();
            Matcher n = NAME.matcher(o);
            Matcher h = HASH.matcher(o);
            if (n.find() && h.find()) {
                out.put(n.group(1).toLowerCase(), h.group(1).toLowerCase());
            }
        }
        return out;
    }
}
