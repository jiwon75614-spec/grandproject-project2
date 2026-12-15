// 배포 JS의 rawScore 로 70쌍 확률을 직접 계산해 Python 결과와 비교
const fs = require("fs");
require("./porcupine_predictor_v2_nocrowd.js");
const P = globalThis.PorcupinePredictor;
const lines = fs.readFileSync("field_eval_deployed_X.csv", "utf8").trim().split("\n");
const head = lines[0].split(",");
const py = fs.readFileSync("field_eval_deployed_pairs.csv", "utf8").replace(/^﻿/, "").trim().split("\n");
const pcol = py[0].split(",").indexOf("p_deployed");
let maxd = 0;
for (let i = 1; i < lines.length; i++) {
  const v = lines[i].split(",").map(Number);
  const x = P.model.features.map(f => v[head.indexOf(f)]);
  const p = 1 / (1 + Math.exp(-P.rawScore(x)));
  maxd = Math.max(maxd, Math.abs(p - Number(py[i].split(",")[pcol])));
}
console.log("rows", lines.length - 1, "max |p_js - p_py|", maxd);
