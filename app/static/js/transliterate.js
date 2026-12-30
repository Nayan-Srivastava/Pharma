(function () {
  var PHRASE_MAP = {
    "medical": "मेडिकल", "medicals": "मेडिकल्स", "medicos": "मेडिकोज़", "medicare": "मेडीकेयर",
    "medicine": "मेडिसिन", "medicines": "मेडिसिन्स", "store": "स्टोर", "stores": "स्टोर्स",
    "pharmacy": "फार्मेसी", "pharma": "फार्मा", "chemist": "केमिस्ट", "chemists": "केमिस्ट्स",
    "druggist": "ड्रगिस्ट", "druggists": "ड्रगिस्ट्स", "healthcare": "हेल्थकेयर",
    "clinic": "क्लिनिक", "hospital": "हॉस्पिटल", "general": "जनरल",
    "agency": "एजेंसी", "agencies": "एजेंसीज", "enterprises": "एंटरप्राइजेज",
    "traders": "ट्रेडर्स", "sons": "सन्स", "brothers": "ब्रदर्स", "new": "न्यू",
    "rama": "रामा", "ram": "राम", "shri": "श्री", "sri": "श्री", "krishna": "कृष्ण",
    "shiv": "शिव", "ganesh": "गणेश", "hanuman": "हनुमान", "guru": "गुरु", "nanak": "नानक",
    "jan": "जन", "aushadhi": "औषधि", "kendra": "केंद्र", "bhandar": "भंडार",
    "seva": "सेवा", "sadan": "सदन", "shop": "दुकान", "no.": "नं.", "no": "नं.",
    "ground": "ग्राउंड", "floor": "फ्लोर", "first": "फर्स्ट", "second": "सेकंड",
    "market": "मार्केट", "bazar": "बाज़ार", "bazaar": "बाज़ार", "chowk": "चौक",
    "road": "रोड", "marg": "मार्ग", "street": "स्ट्रीट", "lane": "लेन",
    "near": "नियर", "opposite": "सामने", "opp": "सामने", "station": "स्टेशन",
    "complex": "कॉम्प्लेक्स", "plaza": "प्लाज़ा", "tower": "टावर", "building": "बिल्डिंग",
    "colony": "कॉलोनी", "vihar": "विहार", "enclave": "एन्क्लेव",
    "sector": "सेक्टर", "block": "ब्लॉक", "nagar": "नगर", "khand": "खंड",
    "puram": "पुरम", "ganj": "गंज", "hazratganj": "हज़रतगंज",
    "lucknow": "लखनऊ", "kanpur": "कानपुर", "varanasi": "वाराणसी",
    "prayagraj": "प्रयागराज", "agra": "आगरा", "noida": "नोएडा", "ghaziabad": "गाजियाबाद",
    "uttar": "उत्तर", "pradesh": "प्रदेश", "india": "भारत",
    "kumar": "कुमार", "sharma": "शर्मा", "verma": "वर्मा", "singh": "सिंह",
    "gupta": "गुप्ता", "agarwal": "अग्रवाल", "mishra": "मिश्रा", "tiwari": "तिवारी",
    "pandey": "पांडे", "yadav": "यादव", "srivastava": "श्रीवास्तव",
    "rajesh": "राजेश", "ankit": "अंकित", "priya": "प्रिया", "ramesh": "रमेश",
    "gomti": "गोमती", "vivek": "विवेक", "patrakar": "पत्रकार"
  };

  var CONSONANTS = [
    ["ksh", "क्ष"], ["gya", "ज्ञ"], ["shr", "श्र"],
    ["kh", "ख"], ["gh", "घ"], ["chh", "छ"], ["ch", "च"], ["jh", "झ"],
    ["th", "थ"], ["dh", "ध"], ["ph", "फ"], ["bh", "भ"], ["sh", "श"],
    ["k", "क"], ["g", "ग"], ["j", "ज"], ["t", "त"], ["d", "द"],
    ["n", "न"], ["p", "प"], ["f", "फ"], ["b", "ब"], ["m", "म"],
    ["y", "य"], ["r", "र"], ["l", "ल"], ["v", "व"], ["w", "व"],
    ["s", "स"], ["h", "ह"], ["z", "ज़"], ["q", "क"], ["c", "क"], ["x", "क्स"]
  ];

  var VOWELS_INDEP = [
    ["aa", "आ"], ["ee", "ई"], ["oo", "ऊ"], ["ai", "ऐ"], ["au", "औ"],
    ["a", "अ"], ["i", "इ"], ["u", "उ"], ["e", "ए"], ["o", "ओ"]
  ];

  var VOWELS_MATRA = [
    ["aa", "ा"], ["ee", "ी"], ["oo", "ू"], ["ai", "ै"], ["au", "ौ"],
    ["a", ""], ["i", "ि"], ["u", "ु"], ["e", "े"], ["o", "ो"]
  ];

  function transliterateWord(word) {
    var low = word.toLowerCase();
    if (Object.prototype.hasOwnProperty.call(PHRASE_MAP, low)) {
      return PHRASE_MAP[low];
    }
    if (!/[a-z]/.test(low)) return word;

    var out = "";
    var i = 0;
    var n = low.length;
    while (i < n) {
      var ch = low[i];
      if (ch < "a" || ch > "z") {
        out += word[i];
        i += 1;
        continue;
      }

      var matchedCons = null;
      for (var c = 0; c < CONSONANTS.length; c++) {
        if (low.indexOf(CONSONANTS[c][0], i) === i) {
          matchedCons = CONSONANTS[c];
          break;
        }
      }
      if (matchedCons) {
        out += matchedCons[1];
        i += matchedCons[0].length;
        var matchedMatra = null;
        for (var v = 0; v < VOWELS_MATRA.length; v++) {
          if (low.indexOf(VOWELS_MATRA[v][0], i) === i) {
            matchedMatra = VOWELS_MATRA[v];
            break;
          }
        }
        if (matchedMatra) {
          i += matchedMatra[0].length;
          if (matchedMatra[0] === "a" && i === n) {
            out += "ा";
          } else {
            out += matchedMatra[1];
          }
        } else if (i < n && low[i] >= "a" && low[i] <= "z") {
          out += "्";
        }
        continue;
      }

      var matchedV = null;
      for (var k = 0; k < VOWELS_INDEP.length; k++) {
        if (low.indexOf(VOWELS_INDEP[k][0], i) === i) {
          matchedV = VOWELS_INDEP[k];
          break;
        }
      }
      if (matchedV) {
        out += matchedV[1];
        i += matchedV[0].length;
      } else {
        out += word[i];
        i += 1;
      }
    }
    return out;
  }

  function transliterateText(text) {
    if (!text || !text.trim()) return "";
    var result = "";
    var buf = "";
    for (var i = 0; i < text.length; i++) {
      var ch = text[i];
      if (/[A-Za-z0-9.]/.test(ch)) {
        buf += ch;
      } else {
        if (buf) {
          result += transliterateWord(buf);
          buf = "";
        }
        result += ch;
      }
    }
    if (buf) result += transliterateWord(buf);
    return result;
  }

  document.addEventListener("DOMContentLoaded", function () {
    var pairs = [
      ["pharmacy_name", "pharmacy_name_hi"],
      ["licence_holder", "licence_holder_hi"],
      ["licence_holder_address", "licence_holder_address_hi"],
      ["premises_address", "premises_address_hi"],
      ["pharmacist_name", "pharmacist_name_hi"],
      ["store_timing", "store_timing_hi"]
    ];

    pairs.forEach(function (pair) {
      var src = document.getElementById(pair[0]);
      var dst = document.getElementById(pair[1]);
      if (!src || !dst) return;

      var timer = null;

      dst.addEventListener("input", function () {
        dst.dataset.manual = dst.value.trim() ? "1" : "0";
      });

      src.addEventListener("input", function () {
        if (dst.dataset.manual === "1") return;
        var val = src.value;
        dst.value = transliterateText(val);

        if (timer) clearTimeout(timer);
        if (!val.trim()) return;
        timer = setTimeout(function () {
          if (dst.dataset.manual === "1") return;
          fetch("/admin/transliterate?text=" + encodeURIComponent(val))
            .then(function (r) { return r.ok ? r.json() : null; })
            .then(function (data) {
              if (data && typeof data.hindi === "string" && dst.dataset.manual !== "1") {
                dst.value = data.hindi;
              }
            })
            .catch(function () {});
        }, 250);
      });
    });
  });
})();
