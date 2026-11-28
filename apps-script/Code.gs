// ─── 1. TẠO MENU TRÊN THANH CÔNG CỤ ───
function onOpen() {
  var ui = SpreadsheetApp.getUi();
  ui.createMenu('📰 Bryan News')
    .addItem('🚀 Gửi Bản Tin Bnews Mới Nhất', 'sendDailyNewsletter')
    .addToUi();
}

// ─── 2. GỬI BẢN TIN ĐỒNG LOẠT CHO SUBSCRIBERS ───
function sendDailyNewsletter() {
  var ui = SpreadsheetApp.getUi();
  var response = ui.alert(
    'Xác nhận gửi',
    'Bạn có chắc chắn muốn gửi Bản tin Bnews hôm nay tới các Subscribers đang Active?',
    ui.ButtonSet.YES_NO
  );
  if (response !== ui.Button.YES) return;

  var emailUrl = "https://bnews.bryanportfolio.io.vn/newsletter-preview";
  var fetchRes = UrlFetchApp.fetch(emailUrl, { muteHttpExceptions: true, followRedirects: true });
  if (fetchRes.getResponseCode() !== 200) {
    ui.alert('Lỗi', 'Không tải được bản tin từ ' + emailUrl + ' (HTTP ' + fetchRes.getResponseCode() + ').', ui.ButtonSet.OK);
    return;
  }
  var htmlContent = fetchRes.getContentText("UTF-8");

  var sheet = SpreadsheetApp.getActiveSpreadsheet().getSheetByName("Subscribers");
  if (!sheet) {
    ui.alert('Lỗi', 'Không tìm thấy tab "Subscribers". Vui lòng kiểm tra lại tên tab!', ui.ButtonSet.OK);
    return;
  }

  var data = sheet.getDataRange().getValues();
  var sentCount = 0;
  var today = new Date().toLocaleDateString('vi-VN');

  for (var i = 1; i < data.length; i++) {
    var name = data[i][0] || "Độc giả Bnews";
    var email = data[i][1];
    var status = data[i][2];

    if (email && status === "Active") {
      GmailApp.sendEmail(email, "BNEWS | BẢN TIN TÀI CHÍNH & THANH TOÁN SỐ", "", {
        htmlBody: htmlContent,
        name: "Bnews Editorial"
      });
      sheet.getRange(i + 1, 5).setValue(today);
      sentCount++;
    }
  }

  ui.alert('Thành công', 'Đã gửi bản tin tới ' + sentCount + ' độc giả.', ui.ButtonSet.OK);
}

// ─── 3. WEBHOOK NHẬN ĐĂNG KÝ EMAIL TỰ ĐỘNG TỪ WEBSITE ───
function doPost(e) {
  var lock = LockService.getScriptLock();
  lock.tryLock(10000); // Khóa tránh xung đột khi nhiều người đăng ký cùng lúc

  try {
    var sheet = SpreadsheetApp.getActiveSpreadsheet().getSheetByName("Subscribers");
    if (!sheet) {
      sheet = SpreadsheetApp.getActiveSpreadsheet().insertSheet("Subscribers");
      sheet.appendRow(["Họ và Tên", "Email", "Trạng Thái", "Ngày Đăng Ký", "Lần Gửi Cuối"]);
    }

    // Đọc dữ liệu từ Website gửi lên
    var data = {};
    if (e.postData && e.postData.contents) {
      try {
        data = JSON.parse(e.postData.contents);
      } catch (err) {
        data = e.parameter || {};
      }
    } else {
      data = e.parameter || {};
    }

    var email = (data.email || "").trim().toLowerCase();
    var name = (data.name || "Độc giả Bnews").trim();
    var source = (data.source || "Website Bnews").trim();

    if (!email || email.indexOf("@") === -1) {
      return ContentService.createTextOutput(JSON.stringify({ result: "error", message: "Email không hợp lệ" }))
        .setMimeType(ContentService.MimeType.JSON);
    }

    // Kiểm tra trùng lặp email
    var values = sheet.getDataRange().getValues();
    for (var i = 1; i < values.length; i++) {
      if (values[i][1] && values[i][1].toString().trim().toLowerCase() === email) {
        // Đã có trong danh sách -> Cập nhật trạng thái Active nếu trước đó từng hủy
        sheet.getRange(i + 1, 3).setValue("Active");
        return ContentService.createTextOutput(JSON.stringify({ result: "success", message: "Email đã tồn tại, đã kích hoạt lại" }))
          .setMimeType(ContentService.MimeType.JSON);
      }
    }

    // Thêm dòng mới: [Họ và Tên, Email, Trạng Thái, Ngày Đăng Ký, Lần Gửi Cuối]
    var today = new Date().toLocaleDateString("vi-VN");
    sheet.appendRow([name, email, "Active", today, ""]);

    return ContentService.createTextOutput(JSON.stringify({ result: "success", message: "Đăng ký thành công" }))
      .setMimeType(ContentService.MimeType.JSON);

  } catch (error) {
    return ContentService.createTextOutput(JSON.stringify({ result: "error", message: error.toString() }))
      .setMimeType(ContentService.MimeType.JSON);
  } finally {
    lock.releaseLock();
  }
}
