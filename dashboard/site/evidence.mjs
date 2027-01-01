// Fixed records from run 53149545942. Workflow success cannot change the verdict.
export const reports = [
  ['sg_alu32', 164585381557, '74ba1be16b1f7fdd574385045bc83566262b04d33fd3a8e4ab567e57167f6c11'],
  ['sg_mac', 164585381855, '20d004caf04b5ad8e44e0ed585d0bdea21c637e55aea094c7d5defd798026d06']
];
export const physicalLabels = {
  en: ['Rejected', 'Corner', 'Setup slack', 'Hold slack', 'Unavailable', 'Open log'],
  te: ['తిరస్కరించబడింది', 'కార్నర్', 'సెటప్ స్లాక్', 'హోల్డ్ స్లాక్', 'అందుబాటులో లేదు', 'లాగ్ తెరవండి'],
  hi: ['अस्वीकृत', 'कॉर्नर', 'सेटअप स्लैक', 'होल्ड स्लैक', 'अनुपलब्ध', 'लॉग खोलें'],
  'zh-Hant': ['已拒絕', '分析角', '建立裕量', '保持裕量', '無法取得', '開啟記錄'],
  'zh-Hans': ['已拒绝', '分析角', '建立裕量', '保持裕量', '不可用', '打开日志'],
  ja: ['不合格', 'コーナー', 'セットアップ余裕', 'ホールド余裕', '取得不可', 'ログを開く'],
  ko: ['거부됨', '코너', '셋업 여유', '홀드 여유', '사용 불가', '로그 열기'],
  es: ['Rechazado', 'Esquina', 'Margen de establecimiento', 'Margen de retención', 'No disponible', 'Ver registro'],
  fr: ['Rejeté', 'Coin', 'Marge de prépositionnement', 'Marge de maintien', 'Indisponible', 'Voir le journal'],
  de: ['Abgelehnt', 'Eckfall', 'Setup-Reserve', 'Hold-Reserve', 'Nicht verfügbar', 'Protokoll öffnen'],
  pt: ['Rejeitado', 'Canto', 'Margem de preparação', 'Margem de retenção', 'Indisponível', 'Abrir registro'],
  ar: ['مرفوض', 'ركن التحليل', 'هامش الإعداد', 'هامش التثبيت', 'غير متاح', 'فتح السجل']
};

export function checkedReport([design, , digest], report) {
  if (report?.archive !== digest || report.design !== design ||
      report.source !== '169a478a5bc63c0a92a14bb1faaaf0b145fe3a7b2e946218d614827b46fa9bfc' ||
      report.status !== 'REJECTED' || !Array.isArray(report.errors) ||
      !report.errors.length || !report.errors.every(e => typeof e === 'string' && e.length))
    throw Error('Evidence mismatch');
  const corners = Object.keys(report.timing_ns_and_counts);
  if (corners.length !== 9 ||
      !corners.every(c => /^(nom|min|max)_(tt_025C_1v80|ss_100C_1v60|ff_n40C_1v95)$/.test(c)))
    throw Error('Corner coverage');
  return report;
}
