using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Collections.Generic;
using libMBIN;

class Program {
    static Dictionary<string,Type> _map;
    static Type _baseT;

    static void BuildMap() {
        var asm = typeof(NMSTemplate).Assembly;
        _baseT = typeof(NMSTemplate);
        _map = new Dictionary<string,Type>();
        foreach (var t in asm.GetTypes()) {
            if (_baseT.IsAssignableFrom(t) && !t.IsAbstract) {
                var key = Norm(t.Name);
                if (!_map.ContainsKey(key)) _map[key] = t;
            }
        }
    }
    static string Norm(string s) {
        var arr = s.ToLowerInvariant().Where(c=>char.IsLetterOrDigit(c)).ToArray();
        return new string(arr);
    }
    static Type Resolve(string fileName) {
        // strip extensions, normalize
        var stem = fileName;
        foreach (var ext in new[]{".mbin",".global",".pc",".xboxcert",".legacy"})
            stem = stem.Replace(ext,"");
        var n = Norm(stem);
        // candidate keys to try
        var cands = new List<string>{ n, "gc"+n };
        foreach (var c in cands) if (_map.ContainsKey(c)) return _map[c];
        // suffix: a type whose norm name == n with leading prefix stripped
        // try stripping known prefixes from file stem
        foreach (var pre in new[]{"nmsreality","nms","reality"}) if (n.StartsWith(pre)) {
            var n2 = n.Substring(pre.Length);
            foreach (var c in new[]{n2,"gc"+n2}) if (_map.ContainsKey(c)) return _map[c];
        }
        // last resort: unique type whose norm endswith n or n endswith norm
        var hits = _map.Where(kv=> kv.Key.EndsWith(n) || n.EndsWith(kv.Key)).Select(kv=>kv.Value).ToList();
        if (hits.Count==1) return hits[0];
        return null;
    }

    static int Main(string[] args) {
        BuildMap();
        if (args.Length>0 && args[0]=="list") {
            foreach (var kv in _map.OrderBy(k=>k.Key))
                if (args.Length<2 || kv.Key.Contains(args[1].ToLower()))
                    Console.WriteLine($"{kv.Value.Name}");
            return 0;
        }
        if (args.Length>=2 && args[0]=="fields") {
            var t = Resolve(args[1]) ?? _map.Values.FirstOrDefault(x=>x.Name==args[1]);
            if(t==null){Console.Error.WriteLine("no type");return 2;}
            foreach(var f in t.GetFields()){
                int off=-1; try{off=NMSTemplate.OffsetOf(t,f.Name);}catch{}
                Console.WriteLine($"0x{off:X3}  {f.FieldType.Name,-28} {f.Name}");
            }
            return 0;
        }
        if (args.Length>=3 && args[0]=="header") {
            // header <className> <outheaderfile>
            var t = Resolve(args[1]) ?? _map.Values.FirstOrDefault(x=>x.Name==args[1]);
            if (t==null){Console.Error.WriteLine("no type "+args[1]);return 2;}
            var inst = NMSTemplate.TemplateFromName(t.Name);
            string tmp=Path.GetTempFileName();
            inst.WriteToMbin(tmp);
            var bytes=File.ReadAllBytes(tmp);
            File.WriteAllBytes(args[2], bytes[..0x60]);
            Console.WriteLine($"{t.Name} header written; full empty mbin {bytes.Length}B; guid bytes:");
            Console.WriteLine(BitConverter.ToString(bytes[0..0x60]).Replace("-"," "));
            return 0;
        }
        if (args.Length>=3 && args[0]=="decompile") {
            // args: decompile <rawfile> <outmxml> [origFilename]
            string raw=args[1], outp=args[2];
            string fn = args.Length>=4 ? args[3] : Path.GetFileName(raw);
            var t = Resolve(fn);
            if (t==null) { Console.Error.WriteLine($"UNRESOLVED class for {fn}"); return 2; }
            try {
                using var ms = new MemoryStream(File.ReadAllBytes(raw));
                using var br = new BinaryReader(ms);
                var tmpl = NMSTemplate.DeserializeBinaryTemplate(br, t.Name);
                if (tmpl==null) { Console.Error.WriteLine($"NULL template {t.Name}"); return 3; }
                tmpl.WriteToMxml(outp, true, false);
                long consumed = ms.Position, total = ms.Length;
                Console.WriteLine($"OK {fn} -> {t.Name}  consumed {consumed}/{total} bytes");
                return 0;
            } catch (Exception e) {
                var ie=e; while(ie.InnerException!=null) ie=ie.InnerException;
                Console.Error.WriteLine($"ERROR {fn} as {t.Name}: {e.GetType().Name}: {e.Message}");
                Console.Error.WriteLine($"  INNER: {ie.GetType().Name}: {ie.Message}");
                Console.Error.WriteLine(ie.StackTrace?.Split('\n').FirstOrDefault());
                return 4;
            }
        }
        Console.Error.WriteLine("usage: mbinx list [filter] | decompile <raw> <out.mxml> [origname]");
        return 1;
    }
}
