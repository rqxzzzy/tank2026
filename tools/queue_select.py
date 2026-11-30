"""排队切换：轮询直到 select 成功（409 表示有换版对战在打）。

用法: python rl/queue_select.py 14400 [超时分钟数]
"""
import sys
import time

sys.path.insert(0, r"D:\seedcup\work")
import plat  # noqa: E402


def main():
    sid = int(sys.argv[1])
    minutes = float(sys.argv[2]) if len(sys.argv) > 2 else 40
    h = plat.login()
    end = time.time() + minutes * 60
    while time.time() < end:
        d = plat.listing(h)
        print("[%s] final=%s pending=%s  尝试 select(%d)" % (
            time.strftime("%H:%M:%S"), d.get("final_id"), d.get("pending_final_id"), sid), flush=True)
        try:
            plat.select(h, sid)
            d2 = plat.listing(h)
            print("✓ 切换已入队：pending=%s final=%s" % (
                d2.get("pending_final_id"), d2.get("final_id")), flush=True)
            return
        except Exception as e:
            if "409" in str(e):
                time.sleep(20)
                continue
            print("其他错误：%s" % str(e)[:150], flush=True)
            return
    print("超时未切换成功", flush=True)


if __name__ == "__main__":
    main()
